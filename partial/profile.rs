use super::*;

pub(super) fn observe(e: &Expr) {
    if !Loop::active() {
        return;
    }
    match e {
        Expr::Func(f) => crate::probe(
            f.module.as_deref().unwrap_or("global"),
            &f.name,
            f.args.len(),
        ),
        Expr::Binary { op, lhs, rhs, .. } => {
            let leaf = |e: &Expr| matches!(e, Expr::Number(..) | Expr::Var { .. });
            let kind = match op {
                BinOp::And | BinOp::Or => "lazy",
                _ if leaf(lhs) && leaf(rhs) => "simple",
                _ => "other",
            };
            crate::probe("binary", kind, 2);
        }
        _ => {}
    }
}
