// Syntax only. Values and module owners may change on every evaluation.
use crate::ast::{BinOp, CallArg, Expr, FuncCall, Template};

#[derive(Clone, Copy, PartialEq)]
pub(crate) enum Plan {
    Ordinary,
    Numeric,
    Leaf,
    Type,
    Predicate,
    Channel,
    Product,
}

fn numeric(e: &Expr) -> bool {
    matches!(e, Expr::Var { .. }) || matches!(e, Expr::Number(_, u) if u.is_empty())
}

fn text(e: &Expr) -> Option<&str> {
    match e {
        Expr::Ident(Template::Lit(t)) | Expr::QuotedString(Template::Lit(t)) => Some(t),
        _ => None,
    }
}

fn positional(f: &FuncCall) -> bool {
    f.args.iter().all(|a| !a.splat && a.name.is_none())
}

pub(crate) fn classify(op: BinOp, lhs: &Expr, rhs: &Expr) -> Plan {
    use BinOp::*;
    use Plan::*;
    match op {
        Add | Sub | Mul | Mod | Lt | Le | Gt | Ge if numeric(rhs) && numeric(lhs) => Numeric,
        Eq | Neq => match lhs {
            Expr::Var { .. }
                if matches!(rhs, Expr::Bool(_) | Expr::Null | Expr::Number(..))
                    || text(rhs).is_some() =>
            {
                Leaf
            }
            Expr::Func(f)
                if f.name == "type-of"
                    && text(rhs).is_some()
                    && f.args.len() == 1
                    && matches!(f.args[0].value, Expr::Var { .. })
                    && positional(f) =>
            {
                Type
            }
            Expr::Func(f)
                if f.name == "has-key" && f.module.is_some() && matches!(rhs, Expr::Bool(_)) =>
            {
                Predicate
            }
            _ => Ordinary,
        },
        Lt | Le | Gt | Ge => match (lhs, rhs) {
            (Expr::Func(a), Expr::Func(b))
                if a.name == "channel"
                    && b.name == "channel"
                    && a.module.is_some()
                    && b.module.is_some() =>
            {
                Channel
            }
            _ => Ordinary,
        },
        Add => {
            let first = if let Expr::Paren(e) = lhs { e } else { lhs };
            match (first, rhs) {
                (
                    Expr::Binary {
                        op: Mul,
                        plan: Numeric,
                        ..
                    },
                    Expr::Func(f),
                ) if f.name == "get" && f.module.is_some() => Product,
                _ => Ordinary,
            }
        }
        _ => Ordinary,
    }
}

// Use the first argument's padding. No added field in the boxed FuncCall.
pub(crate) fn mark_pair(name: &str, args: &mut [CallArg]) {
    if name != "if" {
        return;
    }
    let [condition, yes, _] = args else { return };
    let (Expr::Func(has), Expr::Func(get)) = (&condition.value, &yes.value) else {
        return;
    };
    if has.name != "map-has-key" || get.name != "map-get" || !positional(has) || !positional(get) {
        return;
    }
    let ([a, k], [b, j]) = (has.args.as_ref(), get.args.as_ref()) else {
        return;
    };
    let (Expr::Var { name: x, .. }, Expr::Var { name: y, .. }) = (&a.value, &b.value) else {
        return;
    };
    condition.paired = x == y && text(&k.value).is_some() && text(&k.value) == text(&j.value);
}
