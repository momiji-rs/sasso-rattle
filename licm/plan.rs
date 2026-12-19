// One plan per dynamic @each. The first iteration runs in source order,
// including builtin diagnostics. Nothing is evaluated on an empty loop.
use super::*;
use crate::ast::{EachStmt, VarDecl};
use crate::value::Map;
use std::cell::Cell;

thread_local! {
    static LIMIT: Cell<usize> = const { Cell::new(0) };
}

pub(crate) fn configure(mode: &str) {
    LIMIT.set(match mode.trim_end_matches("-c") {
        "off" => 0,
        "first" => 1,
        "prefix" => 8,
        _ => panic!("unknown prefix mode"),
    });
}

pub(super) struct Plan<'a> {
    input: &'a str,
    map: Map,
    version: u64,
    slots: Vec<(&'a str, Value)>,
    pub(super) len: usize,
}

impl<'a> Plan<'a> {
    pub(super) fn prepare(ev: &Evaluator<'_>, e: &'a EachStmt, n: usize) -> Option<Self> {
        let limit = LIMIT.get();
        if n < 2 || limit == 0 {
            return None;
        }
        let Stmt::VarDecl(first) = e.body.first()? else {
            return None;
        };
        let Expr::Func(call) = &first.value else {
            return None;
        };
        if call.name != "map-get" || call.args.len() != 2 {
            return None;
        }
        let Expr::Var { name, .. } = &call.args[0].value else {
            return None;
        };
        if e.vars.iter().any(|v| v == name.as_ref())
            || ev.options.source_map
            || ev.options.plain_css
            || ev.in_plain_css
            || ev.in_supports_declaration
            || ev.options.quiet_deps.is_some()
            || !ev.options.functions.is_empty()
            || !ev.star_modules.is_empty()
            || !ev.star_user_modules.is_empty()
            || ev.fn_version == u64::MAX
        {
            return None;
        }
        let Value::Map(map) = ev.lookup(name)? else {
            return None;
        };
        let mut plan = Self {
            input: name,
            map,
            version: ev.fn_version,
            slots: Vec::new(),
            len: 0,
        };
        for stmt in e.body.iter().take(limit) {
            match stmt {
                Stmt::VarDecl(v) if plan.assignment(ev, v) => {
                    if !plan.local(&v.name) {
                        if e.vars.contains(&v.name)
                            || ev.scopes.iter().any(|s| s.borrow().contains_key(&v.name))
                        {
                            break;
                        }
                        plan.slots.push((&v.name, Value::Null));
                    }
                }
                // Branch-local bindings disappear on exit. Admit only
                // updates to slots definitely written on every iteration.
                Stmt::If(branches)
                    if branches.len() == 1
                        && branches[0]
                            .cond
                            .as_ref()
                            .is_some_and(|c| plan.pure(ev, c, 0))
                        && branches[0].body.iter().all(|s| {
                            matches!(
                                s, Stmt::VarDecl(v) if plan.local(&v.name) && plan.assignment(ev, v)
                            )
                        }) => {}
                _ => break,
            }
            plan.len += 1;
        }
        (plan.len != 0).then_some(plan)
    }

    fn local(&self, name: &str) -> bool {
        self.slots.iter().any(|(key, _)| *key == name)
    }

    fn assignment(&self, ev: &Evaluator<'_>, v: &VarDecl) -> bool {
        !v.is_default && !v.is_global && v.namespace.is_none() && self.pure(ev, &v.value, 0)
    }

    fn pure(&self, ev: &Evaluator<'_>, expr: &Expr, depth: u8) -> bool {
        if depth >= 24 || crate::stack::check().is_err() {
            return false;
        }
        let safe = |x: &Expr| self.pure(ev, x, depth + 1);
        match expr {
            Expr::Number(_, unit) => unit.is_empty(),
            Expr::Bool(_) | Expr::Null => true,
            Expr::Ident(t) | Expr::QuotedString(t) => t.as_plain().is_some(),
            Expr::List { items, .. } => items.is_empty(),
            Expr::Paren(x) => safe(x),
            Expr::Binary {
                lhs,
                rhs,
                op: BinOp::Eq | BinOp::Neq,
                ..
            } => safe(lhs) && safe(rhs),
            Expr::Var { name, .. } => self.input == name.as_ref() || self.local(name),
            Expr::Func(c) => {
                c.module.is_none()
                    && matches!(
                        (c.name.as_str(), c.args.len()),
                        ("if", 3)
                            | ("type-of", 1)
                            | ("map-get" | "map-has-key" | "append" | "nth", 2)
                    )
                    && ev.lookup_function(&c.name).is_none()
                    && c.args
                        .iter()
                        .all(|a| !a.splat && a.name.is_none() && safe(&a.value))
            }
            _ => false,
        }
    }

    pub(super) fn capture(&mut self, ev: &Evaluator<'_>) {
        #[cfg(licm_counts)]
        crate::probe("loop", "capture", self.len);
        for (name, value) in &mut self.slots {
            *value = ev.lookup(name).expect("unconditional prefix binding");
        }
    }

    pub(super) fn replay(&self, ev: &mut Evaluator<'_>) -> bool {
        // Keep a strong reference so the allocator cannot recycle the address.
        // Stop trying for the rest of this loop at the first invalidation.
        if self.version != ev.fn_version
            || !matches!(
                ev.lookup(self.input),
                Some(Value::Map(m)) if Rc::ptr_eq(&m.entries, &self.map.entries)
            )
        {
            #[cfg(licm_counts)]
            crate::probe("loop", "invalid", self.len);
            return false;
        }
        #[cfg(licm_counts)]
        crate::probe("loop", "replay", self.len);
        // The unrestricted suffix may have overwritten any of these slots.
        for (name, value) in &self.slots {
            ev.assign(name, value.clone(), VarSpan::default());
        }
        true
    }
}
