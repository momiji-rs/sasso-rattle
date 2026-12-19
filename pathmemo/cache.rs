// One cache per captured function. A miss executes the normal interpreter
// once. Only the statements reached on this input must pass the check.
use super::*;
use std::cell::{Cell, OnceCell};

thread_local! {
    static LIMIT: Cell<usize> = const { Cell::new(0) };
}

pub(crate) fn configure(mode: &str) {
    LIMIT.set(match mode.trim_end_matches("-c") {
        "off" => 0,
        "one" => 1,
        "bounded" => 32,
        _ => panic!("unknown cache mode"),
    });
}

type Key = (bool, Rc<str>);
pub(super) type Slot = OnceCell<Box<RefCell<HashMap<Key, Number>>>>;

pub(super) enum Lookup {
    Skip,
    Hit(Number),
    Miss(Key),
}

#[inline]
fn count(_event: &str, _f: &UserCallable) {
    #[cfg(path_counts)]
    crate::probe(_event, &_f.def.name, 1);
}

pub(super) fn lookup(ev: &Evaluator<'_>, f: &UserCallable, args: &EvaledArgs) -> Lookup {
    let [Value::Str(s)] = &args.0[..] else {
        return Lookup::Skip;
    };
    let limit = LIMIT.get();
    if limit == 0
        || !args.1.is_empty()
        || s.text.len() > 64
        || ev.options.source_map
        || ev.in_plain_css
        || ev.in_supports_declaration
        || !ev.options.functions.is_empty()
        || f.env.len() != 1
        || f.def.params.rest.is_some()
        || f.def.params.params.len() != 1
        || f.def.params.params[0].default.is_some()
    {
        return Lookup::Skip;
    }
    // Exact bytes and quote flag. Sass string equality ignores the flag.
    let key = (s.quoted, s.text.clone());
    if let Some(cache) = f.path_cache.get() {
        let entries = cache.borrow();
        if let Some(n) = entries.get(&key) {
            count("hit", f);
            return Lookup::Hit(n.clone());
        }
        // A full table still serves hits. Avoid validating uncacheable misses.
        if limit > 1 && entries.len() >= limit {
            count("full", f);
            return Lookup::Skip;
        }
    }
    count("miss", f);
    Lookup::Miss(key)
}

impl Lookup {
    pub(super) fn finish(self, f: &UserCallable, clean: bool, value: &Value) {
        let Self::Miss(key) = self else { return };
        if !clean {
            count("rejected", f);
            return;
        }
        let Value::Number(n) = value else {
            count("other", f);
            return;
        };
        if !n.is_unitless() {
            count("other", f);
            return;
        }
        let mut entries = f.path_cache.get_or_init(Default::default).borrow_mut();
        if LIMIT.get() == 1 {
            entries.clear();
        }
        entries.insert(key, n.clone());
        count("stored", f);
    }
}

// Only accept operations on literals and this invocation's local bindings.
// A captured global is outside the local suffix even if it is read through
// a variable hint. All nested expressions must pass, including lazy operands.
fn pure(ev: &Evaluator<'_>, e: &Expr, depth: u8) -> bool {
    if depth >= 32 || crate::stack::check().is_err() {
        return false;
    }
    let safe = |v: &Expr| pure(ev, v, depth + 1);
    match e {
        Expr::Number(_, unit) => unit.is_empty(),
        Expr::Bool(_) | Expr::Null => true,
        Expr::QuotedString(t) | Expr::Ident(t) => t.as_plain().is_some(),
        Expr::Var { name, .. } => ev
            .scopes
            .iter()
            .skip(1)
            .rev()
            .any(|s| s.borrow().contains_key(name)),
        Expr::Paren(v) | Expr::Unary { operand: v, .. } => safe(v),
        Expr::Binary { lhs, rhs, .. } => safe(lhs) && safe(rhs),
        Expr::Map(items, _) => items.iter().all(|(k, v)| safe(k) && safe(v)),
        Expr::Func(c) => {
            let known = match &c.module {
                Some(ns) if !ev.used_user_modules.contains_key(ns) => matches!(
                    (ev.used_modules.get(ns).copied(), c.name.as_str()),
                    (Some("string"), "length" | "slice")
                        | (Some("meta"), "type-of")
                        | (Some("list"), "index")
                        | (Some("map"), "keys" | "get")
                ),
                // Legacy if() is a syntax-level conditional. Its deprecation
                // is emitted while parsing the file, before any cache lookup.
                None => c.name == "if" && c.args.len() == 3,
                _ => false,
            };
            known
                && c.args
                    .iter()
                    .all(|a| a.name.is_none() && !a.splat && safe(&a.value))
        }
        _ => false,
    }
}

// Check conditions and loop bounds here. run_fn_body visits the selected
// bodies separately. Once false, the flag stays false for the invocation.
pub(super) fn safe_step(ev: &Evaluator<'_>, stmt: &Stmt) -> bool {
    match stmt {
        Stmt::Comment(..) => true,
        Stmt::VarDecl(v) => {
            !v.is_global && !v.is_default && v.namespace.is_none() && pure(ev, &v.value, 0)
        }
        Stmt::Return(e) => pure(ev, e, 0),
        Stmt::If(branches) => branches
            .iter()
            .all(|b| b.cond.as_ref().map_or(true, |e| pure(ev, e, 0))),
        Stmt::For(f) => pure(ev, &f.from, 0) && pure(ev, &f.to, 0),
        _ => false,
    }
}
