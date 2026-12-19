// Only a false, effect-free test can discard the suffix. A true test
// can run arbitrary Sass and invalidates everything except the syntax.
use super::*;
use crate::ast::{EachStmt, FuncCall};
use std::cell::Cell;

thread_local! {
    static POLICY: Cell<u8> = const { Cell::new(0) };
}

pub(crate) fn configure(mode: &str) {
    super::scan::configure("rows");
    POLICY.set(match mode.trim_end_matches("-c") {
        "off" => 0,
        "before" => 1,
        "after" => 2,
        "both" => 3,
        "stream" => 4,
        _ => panic!("unknown tail guard mode"),
    });
}

#[inline]
fn note(_event: &str) {
    #[cfg(tail_counts)]
    crate::probe("tail", _event, 0);
}

pub(super) struct Guard<'a> {
    call: &'a FuncCall,
    namespace: &'a str,
    body: &'a [Stmt],
    expected: bool,
    policy: u8,
    len: usize,
}

impl<'a> Guard<'a> {
    pub(super) fn prepare(ev: &Evaluator<'_>, e: &'a EachStmt, len: usize) -> Option<Self> {
        let policy = POLICY.get();
        if policy == 0
            || len < 2
            || ev.options.source_map
            || ev.in_plain_css
            || ev.options.plain_css
            || ev.in_supports_declaration
            || !ev.options.functions.is_empty()
        {
            return None;
        }
        let [Stmt::If(branches)] = &*e.body else {
            return None;
        };
        let [branch] = branches.as_ref() else {
            return None;
        };
        let test = branch.cond.as_ref()?;
        let test = if let Expr::Paren(t) = test { t } else { test };
        let (call, expected) = match test {
            Expr::Binary {
                lhs,
                rhs,
                op: op @ (BinOp::Eq | BinOp::Neq),
                ..
            } => {
                let (Expr::Func(f), Expr::Bool(b)) = (&**lhs, &**rhs) else {
                    return None;
                };
                (f, *b ^ matches!(op, BinOp::Neq))
            }
            Expr::Func(f) => (f, true),
            _ => return None,
        };
        if call.name != "has-key" || call.args.len() != 2 {
            return None;
        }
        let namespace = call.module.as_deref()?;
        // Both inputs must be invariant under bind_each. No interpolation,
        // splats, callbacks or names that alias a destructured loop variable.
        for arg in &call.args {
            let Expr::Var { name, .. } = &arg.value else {
                return None;
            };
            if arg.name.is_some() || arg.splat || e.vars.iter().any(|v| v == name.as_ref()) {
                return None;
            }
        }
        note("candidate");
        Some(Self {
            call,
            expected,
            policy,
            namespace,
            body: &branch.body,
            len,
        })
    }

    // None leaves the condition to normal evaluation. Never run a Sass
    // callback to decide whether the interpreter is needed.
    fn test(&self, ev: &Evaluator<'_>, first: usize) -> Option<bool> {
        // A closure retaining the loop frame could observe its final item.
        if ev.scopes.last().map(Rc::strong_count) != Some(1)
            || !matches!(
                ev.resolve_site(self.call, self.namespace),
                Some(early::Resolved::Builtin("map"))
            )
        {
            note("reject");
            return None;
        }
        // Use the existing variable-only builtin path. Missing variables,
        // empty lists and invalid maps all go through the interpreter.
        let Some(Value::Bool(found)) = ev.residual(self.call, "has-key", Some("map")) else {
            note("fallback");
            return None;
        };
        if found == self.expected {
            note("taken");
            return Some(true);
        }
        note(match first {
            0 => "before",
            1 => "after",
            _ => "late",
        });
        #[cfg(tail_counts)]
        for _ in first..self.len {
            note("skipped");
        }
        Some(false)
    }

    // Return the first unprocessed index. The caller owns the loop scope
    // and always pops it before propagating an error.
    pub(super) fn prefix(
        &self,
        ev: &mut Evaluator<'_>,
        e: &EachStmt,
        items: &Value,
        span: VarSpan,
        parents: &[String],
        sink: &mut Sink<'_>,
    ) -> Result<usize, Error> {
        crate::stack::check()?;
        if self.policy != 4 {
            if self.policy & 1 != 0 && self.test(ev, 0) == Some(false) {
                return Ok(self.len);
            }
            if self.policy & 2 == 0 {
                return Ok(0);
            }
            ev.bind_each(&e.vars, items, 0, span);
            ev.exec(&e.body, parents, sink)?;
            return Ok(if self.test(ev, 1) == Some(false) {
                self.len
            } else {
                1
            });
        }
        // Consume each successful test directly. Recheck both bindings and
        // the callee after every body, even if it appeared to be read-only.
        for i in 0..self.len {
            match self.test(ev, i) {
                Some(false) => return Ok(self.len),
                Some(true) => {
                    ev.bind_each(&e.vars, items, i, span);
                    ev.push_scope(true);
                    let result = ev.exec(self.body, parents, sink);
                    ev.pop_scope();
                    result?;
                    note("direct");
                }
                None if i == 0 => {
                    // An empty list may become a map after the first insert.
                    ev.bind_each(&e.vars, items, i, span);
                    ev.exec(&e.body, parents, sink)?;
                }
                None => return Ok(i),
            }
        }
        Ok(self.len)
    }
}
