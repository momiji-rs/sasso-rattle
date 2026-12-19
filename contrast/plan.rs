// Match a comparison and two assignment-only arms once per dynamic loop.
// All lexical values and module bindings remain live across iterations.
use super::*;
use crate::ast::{FuncCall, VarDecl};
use std::cell::Cell;

thread_local! {
    static MODE: Cell<u8> = const { Cell::new(0) };
}

pub(crate) fn configure(mode: &str) {
    let mode = mode.trim_end_matches("-c");
    super::shades::configure(if matches!(mode, "colors" | "all") {
        "all"
    } else {
        "off"
    });
    MODE.set(match mode {
        "off" | "colors" => 0,
        "branch" => 1,
        "pair" | "all" => 2,
        _ => panic!("unknown contrast mode"),
    });
}

#[inline]
fn note(_event: &str) {
    #[cfg(contrast_counts)]
    crate::probe("contrast", _event, 0);
}

pub(super) struct Plan<'a> {
    setup: &'a [Stmt],
    rest: &'a [Stmt],
    left: &'a Expr,
    right: &'a Expr,
    flag: &'a str,
    result: &'a str,
    yes: &'a FuncCall,
    no: &'a FuncCall,
    gate: Option<(f64, &'a [Stmt])>,
}

fn unparen(e: &Expr) -> &Expr {
    if let Expr::Paren(x) = e {
        x
    } else {
        e
    }
}

fn ordinary(v: &VarDecl) -> bool {
    !v.is_global && !v.is_default && v.namespace.is_none()
}

// Restrict both arguments to the shapes handled by the existing intrinsic.
// In particular, the first assignment cannot affect a read in the second.
fn division<'a>(v: &'a VarDecl, flag: &str) -> Option<&'a FuncCall> {
    let Expr::Func(f) = &v.value else { return None };
    if !ordinary(v) || f.name != "div" || f.module.is_none() || f.args.len() != 2 {
        return None;
    }
    for a in &f.args {
        if a.splat || a.name.is_some() {
            return None;
        }
        let Expr::Binary {
            op: BinOp::Add,
            lhs,
            rhs,
            ..
        } = unparen(&a.value)
        else {
            return None;
        };
        for x in [lhs.as_ref(), rhs.as_ref()] {
            match x {
                Expr::Number(_, u) if u.is_empty() => {}
                Expr::Var { name, .. } if name.as_ref() != flag => {}
                _ => return None,
            }
        }
    }
    Some(f)
}

fn threshold<'a>(stmts: &'a [Stmt], result: &str) -> Option<(f64, &'a [Stmt])> {
    let Stmt::If(branches) = stmts.first()? else {
        return None;
    };
    let [b] = branches.as_ref() else { return None };
    let Expr::Binary {
        op: BinOp::Gt,
        lhs,
        rhs,
        ..
    } = unparen(b.cond.as_ref()?)
    else {
        return None;
    };
    let (Expr::Var { name, .. }, Expr::Number(n, unit)) = (lhs.as_ref(), rhs.as_ref()) else {
        return None;
    };
    (name.as_ref() == result && unit.is_empty()).then_some((*n, &b.body))
}

impl<'a> Plan<'a> {
    pub(super) fn prepare(ev: &Evaluator<'_>, body: &'a [Stmt], count: usize) -> Option<Self> {
        let mode = MODE.get();
        if mode == 0
            || count < 2
            || body.len() < 3
            || ev.options.source_map
            || ev.in_plain_css
            || ev.options.plain_css
            || ev.in_supports_declaration
            || !ev.options.functions.is_empty()
        {
            return None;
        }
        let index = body
            .iter()
            .take(9)
            .position(|s| !matches!(s, Stmt::VarDecl(_)))?;
        let (setup, rest) = body.split_at(index);
        let Stmt::If(branches) = &rest[0] else {
            return None;
        };
        let [yes, no] = branches.as_ref() else {
            return None;
        };
        let Expr::Binary {
            op: BinOp::Gt,
            lhs,
            rhs,
            ..
        } = unparen(yes.cond.as_ref()?)
        else {
            return None;
        };
        let (Expr::Func(a), Expr::Func(b)) = (lhs.as_ref(), rhs.as_ref()) else {
            return None;
        };
        if a.name != "channel" || b.name != "channel" || no.cond.is_some() {
            return None;
        }
        let [Stmt::VarDecl(flag), Stmt::VarDecl(first)] = yes.body.as_ref() else {
            return None;
        };
        let [Stmt::VarDecl(second)] = no.body.as_ref() else {
            return None;
        };
        if !ordinary(flag)
            || !matches!(flag.value, Expr::Bool(true))
            || flag.name == first.name
            || first.name != second.name
        {
            return None;
        }
        let plan = Self {
            setup,
            rest,
            left: lhs,
            right: rhs,
            flag: &flag.name,
            result: &first.name,
            yes: division(first, &flag.name)?,
            no: division(second, &flag.name)?,
            gate: if mode == 2 {
                threshold(&rest[1..], &first.name)
            } else {
                None
            },
        };
        note("plan");
        Some(plan)
    }

    fn evaluate(&self, ev: &mut Evaluator<'_>) -> Option<f64> {
        // A miss may update the same call-site caches as the interpreter.
        // No Sass code runs and no binding changes before all checks pass.
        let Value::Bool(take) = ev.fuse_binary(BinOp::Gt, self.left, self.right)? else {
            return None;
        };
        let selected = if take { self.yes } else { self.no };
        let Value::Number(n) = ev.fused_call(selected, None)? else {
            return None;
        };
        let value = n.value;
        let mut locals = ev.scopes.last()?.borrow_mut();
        if !locals.contains_key(self.result) {
            return None;
        }
        if take {
            *locals.get_mut(self.flag)? = Value::Bool(true);
            note("then");
        } else {
            note("else");
        }
        *locals
            .get_mut(self.result)
            .expect("checked live loop binding") = Value::Number(n);
        Some(value)
    }

    pub(super) fn run(
        &self,
        ev: &mut Evaluator<'_>,
        parents: &[String],
        sink: &mut Sink<'_>,
    ) -> Result<(), Error> {
        crate::stack::check()?;
        // The prefix may contain an arbitrary user call. Execute it exactly
        // once and resume at the first conditional on a guard miss.
        for stmt in self.setup {
            let Stmt::VarDecl(v) = stmt else {
                unreachable!()
            };
            ev.apply_var(v)?;
        }
        let Some(value) = self.evaluate(ev) else {
            note("fallback");
            return ev.exec(self.rest, parents, sink);
        };
        let mut next = 1;
        if let Some((limit, body)) = self.gate {
            next = 2;
            if value > limit {
                note("enter");
                ev.push_scope(true);
                let result = ev.exec(body, parents, sink);
                ev.pop_scope();
                result?;
            } else {
                note("skip");
            }
        }
        if next == self.rest.len() {
            Ok(())
        } else {
            ev.exec(&self.rest[next..], parents, sink)
        }
    }
}
