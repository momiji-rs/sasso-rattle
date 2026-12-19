use super::*;
use std::cell::{Cell, OnceCell};

thread_local! {
    static FLAGS: Cell<u8> = const { Cell::new(0) };
    static AUDIT: Cell<bool> = const { Cell::new(false) };
    static COUNTS: Cell<[usize; 6]> = const { Cell::new([0; 6]) };
}

pub(crate) fn configure(mode: &str) {
    AUDIT.set(mode.starts_with("audit-"));
    FLAGS.set(
        match mode.trim_start_matches("audit-").trim_end_matches("-c") {
            "base" => 0,
            "select" => 1,
            "mixin" => 2,
            "write" => 4,
            "pair" => 3,
            "all" => 7,
            _ => panic!("unknown mode"),
        },
    );
}

pub(crate) fn enabled(flag: u8) -> bool {
    FLAGS.get() & flag != 0
}
pub(crate) fn count(i: usize) {
    if AUDIT.get() {
        let mut c = COUNTS.get();
        c[i] += 1;
        COUNTS.set(c);
    }
}
pub(crate) fn report() {
    if AUDIT.get() {
        eprintln!("OUTPUT {:?}", COUNTS.get());
    }
}

// Recognize an interpolated declaration whose name is produced by an
// existing, pure template function. Resolve the live helper on every call.
pub(super) type Slot = OnceCell<Option<Box<Plan>>>;
pub(super) struct Plan {
    defaults: Vec<Option<Value>>,
    helper: String,
    arguments: Vec<usize>,
    value: usize,
    important: bool,
    lines: SrcLines,
}

impl Plan {
    fn build(owner: &UserCallable) -> Option<Box<Self>> {
        let params = &owner.def.params;
        if params.rest.is_some()
            || params.params.len() > 8
            || owner.env.len() != 1
            || !owner.env_modules.star_modules.is_empty()
            || !owner.env_modules.star_user_modules.is_empty()
        {
            return None;
        }
        let [Stmt::VarDecl(v), Stmt::Decl {
            property,
            value,
            important,
            pos,
            end_line,
            ..
        }] = &*owner.def.body
        else {
            return None;
        };
        if v.is_default || v.is_global || v.namespace.is_some() {
            return None;
        }
        let Expr::Func(call) = &v.value else {
            return None;
        };
        if call.module.is_some() || call.name == "if" || call.name.starts_with("--") {
            return None;
        }
        let Template::Parts(parts) = property else {
            return None;
        };
        let [TplPiece::Interp(key)] = &**parts else {
            return None;
        };
        if !matches!(key.as_ref(),Expr::Var{name,..} if name.as_ref()==v.name.as_str()) {
            return None;
        }
        let mut defaults = Vec::new();
        let mut names = Vec::new();
        for p in params.params.iter() {
            if p.name.as_ref() == v.name.as_str() || names.contains(&p.name.as_ref()) {
                return None;
            }
            names.push(p.name.as_ref());
            defaults.push(match &p.default {
                Some(Expr::QuotedString(t)) => Some(Value::Str(SassStr {
                    text: t.as_plain()?.into(),
                    quoted: true,
                })),
                Some(_) => return None,
                None => None,
            });
        }
        let mut arguments = Vec::new();
        for a in call.args.iter() {
            if a.splat || a.name.is_some() {
                return None;
            }
            let Expr::Var { name, .. } = &a.value else {
                return None;
            };
            arguments.push(names.iter().position(|s| *s == name.as_ref())?);
        }
        let value = names
            .iter()
            .position(|n| super::templates::interpolates(value, n))?;
        Some(Box::new(Self {
            defaults,
            helper: normalize_arg_name(&call.name).into_owned(),
            arguments,
            value,
            important: *important,
            lines: SrcLines {
                start: pos.line,
                end: *end_line,
                start_col: pos.col.saturating_sub(1),
                ..Default::default()
            },
        }))
    }
}

pub(super) fn include(
    ev: &mut Evaluator<'_>,
    owner: &UserCallable,
    args: &EvaledArgs,
    sink: &mut Sink<'_>,
) -> Option<()> {
    if !enabled(2)
        || !sink.is_rule()
        || !args.1.is_empty()
        || ev.decl_prefix.is_some()
        || ev.options.source_map
        || ev.in_plain_css
        || ev.in_supports_declaration
        || !ev.options.functions.is_empty()
    {
        return None;
    }
    let p = owner.output.get_or_init(|| Plan::build(owner)).as_ref()?;
    if args.0.len() > p.defaults.len()
        || p.defaults[args.0.len()..].iter().any(Option::is_none)
        || args.0.iter().any(|a| matches!(a, Value::Slash(..)))
    {
        return None;
    }
    let arg = |i: usize| args.0.get(i).or(p.defaults[i].as_ref());
    let helper = super::templates::lookup(owner, &p.helper)?;
    let params = p
        .arguments
        .iter()
        .map(|&i| arg(i).cloned())
        .collect::<Option<Vec<_>>>()?;
    let Value::Str(name) = super::templates::render(&helper, &params)? else {
        return None;
    };
    let text = interp_checked(arg(p.value)?).ok()?;
    let value = Value::Str(SassStr {
        text: text.into(),
        quoted: false,
    });
    let prop = trim_shared(name.text);
    let saved = ev.enter_origin_file(Some(&owner.origin));
    let lines = ev.stamp(p.lines);
    ev.leave_module_file(saved);
    count(1);
    if enabled(4) && write(sink, &prop, &value, p.important, lines, ev.compressed()) {
        ev.last_child_invisible = false;
        return Some(());
    }
    let css = ev.declared_css(&value);
    if !css.is_empty() {
        sink.push_item(OutItem::Decl {
            prop,
            value: css,
            important: p.important,
            custom: false,
            lines,
            value_span: Default::default(),
        });
        ev.last_child_invisible = false;
    }
    Some(())
}

// Keep selectors and rule boundaries until extension and bubbling finish.
// Group only adjacent, single-line ordinary declarations in a rule sink.
// Each run stores its final declaration's origin for trailing comments.
pub(super) fn write(
    sink: &mut Sink<'_>,
    prop: &str,
    value: &Value,
    important: bool,
    lines: SrcLines,
    compressed: bool,
) -> bool {
    let Sink::Rule { items, .. } = sink else {
        return false;
    };
    let fresh = !matches!(items.last(), Some(OutItem::Run(..)));
    if fresh {
        items.push(OutItem::Run(String::with_capacity(64), lines));
    }
    let Some(OutItem::Run(text, last)) = items.last_mut() else {
        unreachable!()
    };
    let old = text.len();
    if !fresh {
        text.push(if compressed { ';' } else { '\n' });
    }
    let start = text.len();
    text.push_str(prop);
    text.push_str(if compressed { ":" } else { ": " });
    let before = text.len();
    value.write_css(text, compressed);
    if text.len() == before || (!compressed && text[start..].contains('\n')) {
        text.truncate(old);
        if fresh {
            items.pop();
        }
        count(4);
        return false;
    }
    if important {
        text.push_str(if compressed {
            "!important"
        } else {
            " !important"
        });
    }
    *last = lines;
    count(2);
    if fresh {
        count(3);
    }
    true
}
