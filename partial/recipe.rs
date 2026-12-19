// Compile the static part of selected builtin calls. The remaining program
// reads current lexical bindings every time, even across mixin invocations.
use super::*;
use crate::ast::FuncCall;
use crate::value::ColorSpace;
use std::cell::{Cell, OnceCell};

thread_local! {
    static FLAGS: Cell<u8> = const { Cell::new(0) };
    static AUDIT: Cell<bool> = const { Cell::new(false) };
}

pub(crate) fn configure(mode: &str) {
    AUDIT.set(mode.starts_with("audit-"));
    FLAGS.set(
        match mode.trim_start_matches("audit-").trim_end_matches("-c") {
            "base" => 0,
            "module" => 1,
            "global" => 2,
            "both" => 3,
            "reuse" => 7,
            _ => panic!("unknown recipe mode"),
        },
    );
}

pub(crate) type Slot = OnceCell<Option<Box<Recipe>>>;

pub(crate) struct Recipe {
    owner: &'static str,
    op: Op,
}

enum Op {
    Type,
    Divide(Value),
    Channel(ColorSpace, usize),
    Map(bool, Option<Value>, RefCell<Option<(Map, Value)>>),
}

fn literal(e: &Expr) -> Option<Value> {
    match e {
        Expr::Number(n, unit) => Some(Value::Number(Number::with_shared_unit(*n, unit))),
        Expr::Ident(Template::Lit(text)) | Expr::QuotedString(Template::Lit(text)) => {
            Some(Value::Str(SassStr {
                text: Rc::clone(text),
                quoted: matches!(e, Expr::QuotedString(_)),
            }))
        }
        Expr::Bool(b) => Some(Value::Bool(*b)),
        Expr::Null => Some(Value::Null),
        _ => None,
    }
}

fn prepare(owner: &'static str, name: &str, args: &[CallArg]) -> Option<Box<Recipe>> {
    if !matches!(args.first()?.value, Expr::Var { .. }) || args.iter().any(|a| a.splat) {
        return None;
    }
    let positional = args.iter().all(|a| a.name.is_none());
    let op = match (owner, name, args) {
        ("meta", "type-of", [_]) | ("global", "type-of", [_]) if positional => Op::Type,
        ("math", "div", [_, d]) if positional && matches!(d.value, Expr::Number(..)) => {
            Op::Divide(literal(&d.value)?)
        }
        ("color", "channel", [a, b, space])
            if a.name.is_none() && b.name.is_none() && space.name.as_deref() == Some("space") =>
        {
            let Expr::QuotedString(channel) = &b.value else {
                return None;
            };
            let Expr::Ident(space) = &space.value else {
                return None;
            };
            let target = ColorSpace::from_name(space.as_plain()?)?;
            let channel = channel.as_plain()?;
            let idx = target.channel_names().iter().position(|s| *s == channel)?;
            Op::Channel(target, idx)
        }
        ("map", "get" | "has-key", [_, k]) | ("global", "map-get" | "map-has-key", [_, k])
            if positional =>
        {
            let key = match &k.value {
                Expr::Var { .. } => None,
                other => Some(literal(other)?),
            };
            Op::Map(name.ends_with("has-key"), key, RefCell::default())
        }
        _ => return None,
    };
    Some(Box::new(Recipe { owner, op }))
}

fn note(name: &str) {
    if AUDIT.get() {
        crate::probe("recipe", name, 0);
    }
}

impl Evaluator<'_> {
    // This runs only after ordinary user-function and star resolution for
    // globals. Do not intercept a possible host-function invocation.
    #[inline]
    pub(super) fn residual(&self, call: &FuncCall, name: &str) -> Option<Value> {
        let flags = FLAGS.get();
        let module = call.module.as_deref();
        if flags & (if module.is_some() { 1 } else { 2 }) == 0
            || self.in_plain_css
            || self.in_supports_declaration
            || self.options.source_map
        {
            return None;
        }
        let owner = if let Some(ns) = module {
            if self.used_user_modules.contains_key(ns) {
                return None;
            }
            *self.used_modules.get(ns)?
        } else {
            if !self.options.functions.is_empty() {
                return None;
            }
            "global"
        };
        let plan = call
            .recipe
            .get_or_init(|| prepare(owner, name, &call.args))
            .as_ref()?;
        if owner != plan.owner {
            return None;
        }
        let read = |arg: &CallArg| match &arg.value {
            Expr::Var { name, .. } => self.lookup(name).map(Value::without_slash),
            _ => None,
        };
        let first = read(&call.args[0])?;
        let value = match (&plan.op, first) {
            (Op::Type, v) => Value::Str(SassStr {
                text: v.type_name().into(),
                quoted: false,
            }),
            (Op::Divide(Value::Number(d)), Value::Number(n)) => Value::Number(n.div(d)),
            (Op::Channel(space, idx), Value::Color(c)) => {
                use crate::builtins::{channel_number, convert_modern, legacy_to_modern};
                let mc = convert_modern(&legacy_to_modern(&c), *space);
                Value::Number(channel_number(
                    *space,
                    *idx,
                    mc.channels[*idx].unwrap_or(0.0),
                ))
            }
            (Op::Map(has, key, last), Value::Map(map)) => {
                let remember = flags & 4 != 0 && key.is_some() && map.entries.len() >= 32;
                if remember {
                    if let Some((old, result)) = &*last.borrow() {
                        if Rc::ptr_eq(&old.entries, &map.entries) {
                            note("reused");
                            return Some(result.clone());
                        }
                    }
                }
                let dynamic;
                let key = match key {
                    Some(v) => v,
                    None => {
                        dynamic = read(&call.args[1])?;
                        &dynamic
                    }
                };
                let entry = map.get(key);
                let answer = if *has {
                    Value::Bool(entry.is_some())
                } else {
                    entry.cloned().unwrap_or(Value::Null).without_slash()
                };
                if remember {
                    last.replace(Some((map, answer.clone())));
                }
                answer
            }
            _ => return None,
        };
        note(name);
        Some(value)
    }
}
