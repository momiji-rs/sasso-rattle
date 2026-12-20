// Called after both operands returned. Reporting a call name describes the
// expression syntax and does not infer which module or override handled it.
fn observe_fallback(op: BinOp, lhs: &Expr, rhs: &Expr, l: &Value, r: &Value) {
    fn describe(expr: &Expr, v: &Value) -> String {
        let source = match expr {
            Expr::Var { .. } => "var",
            Expr::Number(..) => "literal",
            Expr::Func(f) => &f.name,
            Expr::Binary { .. } => "binary",
            _ => "other",
        };
        let unit = match v {
            Value::Number(n) if n.has_complex_units() => "compound",
            Value::Number(n) if !n.is_unitless() => n.unit(),
            _ => "",
        };
        format!("{source}({}{unit})", v.type_name())
    }
    crate::probe(
        "fallback",
        &format!("{op:?}:{}:{}", describe(lhs, l), describe(rhs, r)),
        0,
    );
}
