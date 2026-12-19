// Lower positional data flow once per lexical closure. The plan contains
// syntax and literal values only. Live helpers are looked up at execution.
use super::*;
use std::cell::{Cell, OnceCell};

thread_local! {
    static ENABLED: Cell<u8> = const { Cell::new(0) };
}

pub(crate) fn configure(mode: &str) {
    ENABLED.set(match mode.trim_end_matches("-c") {
        "off" => 0,
        "function" => 1,
        "mixin" => 2,
        "all" => 3,
        _ => panic!("unknown plan mode"),
    });
}

pub(super) type Slot = OnceCell<Option<Box<Plan>>>;

enum Input {
    Slot(usize),
    Literal(Value),
}
struct Call {
    name: String,
    inputs: Vec<Input>,
}
enum Piece {
    Text(Rc<str>),
    Read(usize),
    Invoke(Call),
}
enum Body {
    String {
        init: Option<Call>,
        replace_if_truthy: Option<usize>,
        pieces: Vec<Piece>,
    },
    Each {
        source: usize,
        include: Call,
    },
}
pub(super) struct Plan {
    defaults: Vec<Option<Value>>,
    body: Body,
}

fn literal(e: &Expr) -> Option<Value> {
    match e {
        Expr::QuotedString(t) => Some(Value::Str(SassStr {
            text: t.as_plain()?.into(),
            quoted: true,
        })),
        Expr::Number(n, u) => Some(Value::Number(Number::with_shared_unit(*n, u))),
        _ => None,
    }
}
fn slot(names: &[&str], e: &Expr) -> Option<usize> {
    let Expr::Var { name, .. } = e else {
        return None;
    };
    names.iter().position(|n| *n == name.as_ref())
}

impl Call {
    fn lower(names: &[&str], name: &str, args: &[CallArg]) -> Option<Self> {
        if args.len() > 8 || name == "if" || name.starts_with("--") {
            return None;
        }
        let mut inputs = Vec::with_capacity(args.len());
        for a in args {
            if a.name.is_some() || a.splat {
                return None;
            }
            inputs.push(match slot(names, &a.value) {
                Some(i) => Input::Slot(i),
                None => Input::Literal(literal(&a.value)?),
            });
        }
        Some(Self {
            name: normalize_arg_name(name).into_owned(),
            inputs,
        })
    }
    fn helper(names: &[&str], e: &Expr) -> Option<Self> {
        let Expr::Func(f) = e else { return None };
        if f.module.is_some() {
            return None;
        }
        Self::lower(names, &f.name, &f.args)
    }
    fn gather(&self, slots: &[&Value], buf: &mut Vec<Value>) {
        buf.clear();
        buf.extend(self.inputs.iter().map(|a| match a {
            Input::Slot(i) => slots[*i].clone(),
            Input::Literal(v) => v.clone(),
        }));
    }
    fn render(
        &self,
        owner: &UserCallable,
        slots: &[&Value],
        buf: &mut Vec<Value>,
    ) -> Option<Value> {
        let target = templates::lookup(owner, &self.name)?;
        self.gather(slots, buf);
        templates::render(&target, buf)
    }
}

fn local(v: &VarDecl) -> bool {
    !v.is_global && !v.is_default && v.namespace.is_none()
}

impl Plan {
    fn lower(owner: &UserCallable, function: bool) -> Option<Box<Self>> {
        let ps = &owner.def.params;
        if ps.rest.is_some()
            || ps.params.len() > 8
            || owner.env.len() != 1
            || !owner.env_modules.star_modules.is_empty()
            || !owner.env_modules.star_user_modules.is_empty()
        {
            return None;
        }
        let mut names = Vec::new();
        let mut defaults = Vec::new();
        for p in &ps.params {
            if names.contains(&p.name.as_ref()) {
                return None;
            }
            names.push(p.name.as_ref());
            defaults.push(match &p.default {
                Some(v) => Some(literal(v)?),
                None => None,
            });
        }
        let body = if function {
            let (last, prefix) = owner.def.body.split_last()?;
            let Stmt::Return(Expr::QuotedString(Template::Parts(parts))) = last else {
                return None;
            };
            let mut init = None;
            let mut replace_if_truthy = None;
            if let Some((Stmt::VarDecl(v), tail)) = prefix.split_first() {
                if !local(v) || names.contains(&v.name.as_str()) {
                    return None;
                }
                init = Some(Call::helper(&names, &v.value)?);
                if !tail.is_empty() {
                    let [Stmt::If(branches)] = tail else {
                        return None;
                    };
                    let [b] = &**branches else { return None };
                    let [Stmt::VarDecl(w)] = &*b.body else {
                        return None;
                    };
                    let cond = b.cond.as_ref()?;
                    let test = slot(
                        &names,
                        match cond {
                            Expr::Paren(inner) => inner,
                            e => e,
                        },
                    )?;
                    if !local(w) || w.name != v.name || slot(&names, &w.value)? != test {
                        return None;
                    }
                    replace_if_truthy = Some(test);
                }
                names.push(&v.name);
            } else if !prefix.is_empty() {
                return None;
            }
            let mut pieces = Vec::new();
            for p in &**parts {
                pieces.push(match p {
                    TplPiece::Lit(t) => Piece::Text(t.clone()),
                    TplPiece::Interp(e) => match slot(&names, e) {
                        Some(i) => Piece::Read(i),
                        None => Piece::Invoke(Call::helper(&names, e)?),
                    },
                });
            }
            Body::String {
                init,
                replace_if_truthy,
                pieces,
            }
        } else {
            let [Stmt::Each(e)] = &*owner.def.body else {
                return None;
            };
            let source = slot(&names, &e.list)?;
            let [Stmt::Include(i)] = &*e.body else {
                return None;
            };
            if e.vars.len() != 2
                || i.module.is_some()
                || i.content.is_some()
                || i.content_params.is_some()
            {
                return None;
            }
            for n in &e.vars {
                if names.contains(&n.as_str()) {
                    return None;
                }
                names.push(n);
            }
            Body::Each {
                source,
                include: Call::lower(&names, &i.name, &i.args)?,
            }
        };
        Some(Box::new(Self { defaults, body }))
    }

    fn bind<'a>(&'a self, args: &'a [Value]) -> Option<Vec<&'a Value>> {
        if args.len() > self.defaults.len() || args.iter().any(|v| matches!(v, Value::Slash(..))) {
            return None;
        }
        let mut slots = Vec::with_capacity(self.defaults.len() + 2);
        slots.extend(args);
        for d in &self.defaults[args.len()..] {
            slots.push(d.as_ref()?);
        }
        Some(slots)
    }
}

pub(super) fn render(owner: &UserCallable, args: &[Value]) -> Option<Value> {
    if ENABLED.get() & 1 == 0 {
        return None;
    }
    let plan = owner
        .plan
        .get_or_init(|| Plan::lower(owner, true))
        .as_ref()?;
    let Body::String {
        init,
        replace_if_truthy,
        pieces,
    } = &plan.body
    else {
        return None;
    };
    let mut slots = plan.bind(args)?;
    let mut buf = Vec::new();
    let initial;
    if let Some(call) = init {
        // Always validate the initializer, even on the override branch.
        initial = call.render(owner, &slots, &mut buf)?;
        let chosen = replace_if_truthy
            .map(|i| slots[i])
            .filter(|v| v.is_truthy())
            .unwrap_or(&initial);
        slots.push(chosen);
    }
    let mut text = String::with_capacity(64);
    for p in pieces {
        match p {
            Piece::Text(t) => text.push_str(t),
            Piece::Read(i) => interp_checked_into(&mut text, slots[*i]).ok()?,
            Piece::Invoke(c) => {
                interp_checked_into(&mut text, &c.render(owner, &slots, &mut buf)?).ok()?
            }
        }
    }
    #[cfg(plan_counts)]
    crate::probe("render", &owner.def.name, args.len());
    Some(Value::Str(SassStr {
        text: text.into(),
        quoted: true,
    }))
}

pub(super) fn include(
    ev: &mut Evaluator<'_>,
    owner: &UserCallable,
    args: &EvaledArgs,
    sink: &mut Sink<'_>,
) -> Option<()> {
    if ENABLED.get() & 2 == 0
        || !args.1.is_empty()
        || ev.options.source_map
        || ev.in_plain_css
        || ev.in_supports_declaration
        || !ev.options.functions.is_empty()
        || ev.decl_prefix.is_some()
        || !output::enabled(2)
        || output::enabled(4)
    {
        return None;
    }
    let Sink::Rule { items, .. } = sink else {
        return None;
    };
    let start = items.len();
    let plan = owner
        .plan
        .get_or_init(|| Plan::lower(owner, false))
        .as_ref()?;
    let Body::Each { source, include } = &plan.body else {
        return None;
    };
    let mut slots = plan.bind(&args.0)?;
    let Value::Map(map) = slots[*source] else {
        return None;
    };
    let helper = owner
        .env_mixins
        .iter()
        .rev()
        .flatten()
        .find_map(|f| f.borrow().get(&include.name).cloned())?;
    let invisible = ev.last_child_invisible;
    let mut row = (Vec::new(), Vec::new(), args.2);
    for (k, v) in map.entries.iter() {
        slots.extend([k, v]);
        include.gather(&slots, &mut row.0);
        slots.truncate(plan.defaults.len());
        // In pair mode the pure helper can only append to the rule. Restore
        // both visible effects before the interpreter retries the whole map.
        if output::include(ev, &helper, &row, sink).is_none() {
            let Sink::Rule { items, .. } = sink else {
                unreachable!()
            };
            #[cfg(plan_counts)]
            crate::probe("retry", &owner.def.name, items.len() - start);
            items.truncate(start);
            ev.last_child_invisible = invisible;
            return None;
        }
        #[cfg(plan_counts)]
        crate::probe("row", &owner.def.name, row.0.len());
    }
    #[cfg(plan_counts)]
    crate::probe("each", &owner.def.name, args.0.len());
    Some(())
}

// Preserve leading zeroes and quote state when estimating the potential
// for repeated short decimal inputs. No argument data enters timed builds.
#[cfg(plan_counts)]
pub(super) fn observe(name: &str, args: &[Value]) {
    let Some(first) = args.first() else { return };
    crate::probe(first.type_name(), name, args.len());
    if let [Value::Str(s)] = args {
        if (1..=8).contains(&s.text.len()) && s.text.bytes().all(|b| b.is_ascii_digit()) {
            let kind = if s.quoted { "quoted" } else { "bare" };
            crate::probe(&format!("{kind}-{}", s.text), name, args.len());
        }
    }
}
