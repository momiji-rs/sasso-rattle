// Observe the syntax before evaluation. Names are reported only for the
// pinned public framework inputs. No expression is evaluated a second time.
fn observe_template(op: BinOp, left: &Expr, right: &Expr) {
    let Expr::Var { name, .. } = left else { return };
    let (kind, pieces) = match right {
        Expr::QuotedString(Template::Parts(p)) => ("quoted", p),
        Expr::Ident(Template::Parts(p)) => ("ident", p),
        _ => return,
    };
    let layout = match &**pieces {
        [] => "empty",
        [TplPiece::Lit(_)] => "literal",
        [TplPiece::Interp(_)] => "interpolation",
        _ => "mixed",
    };
    crate::probe("template", &format!("{op:?}:{name}:{kind}:{layout}"), 0);
}
