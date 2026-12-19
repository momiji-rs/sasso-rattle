// read_site may hold an immutable frame borrow while it invokes the callback.
// The only nested work here is another read and pure arithmetic. In particular,
// never run the ordinary evaluator (or host code) under that borrow.
impl Evaluator<'_> {
    #[inline]
    fn read_number(
        &self,
        e: &Expr,
        use_number: impl Fn(&Number) -> Option<Value>,
    ) -> Option<Value> {
        match e {
            Expr::Var { name, hint, .. } => self.read_site(name, hint, |v| match v {
                Value::Number(n) => use_number(n),
                _ => None,
            })?,
            Expr::Number(n, u) => use_number(&Number::with_shared_unit(*n, u)),
            _ => None,
        }
    }

    #[inline]
    pub(super) fn dimensional_binary(&self, op: BinOp, lhs: &Expr, rhs: &Expr) -> Option<Value> {
        use BinOp::*;
        // Multiplication and modulo keep their previous unit semantics.
        if matches!(op, Mul | Mod)
            || self.options.source_map
            || self.in_plain_css
            || self.in_supports_declaration
        {
            return self.quick_binary(op, lhs, rhs);
        }
        if cfg!(retry) {
            if let Some(v) = self.quick_binary(op, lhs, rhs) {
                return Some(v);
            }
        }
        self.read_number(lhs, |a| {
            if a.is_unitless() {
                if cfg!(retry) {
                    return None;
                }
                let b = self.unitless_leaf(rhs)?;
                return Self::unitless_result(op, a.value, b);
            }
            if a.has_complex_units() {
                return None;
            }
            self.read_number(rhs, |b| {
                // unit() alone would accept the first numerator of a compound unit.
                if b.has_complex_units() || a.unit() != b.unit() {
                    return None;
                }
                #[cfg(numeric_counts)]
                crate::probe(
                    "same",
                    match op {
                        Add => "add",
                        Sub => "sub",
                        Ge => "ge",
                        Gt => "gt",
                        Le => "le",
                        Lt => "lt",
                        _ => unreachable!(),
                    },
                    2,
                );
                Some(match op {
                    Add => Value::Number(a.copy_units(a.value + b.value)),
                    Sub => Value::Number(a.copy_units(a.value - b.value)),
                    Ge => Value::Bool(a.value >= b.value),
                    Gt => Value::Bool(a.value > b.value),
                    Le => Value::Bool(a.value <= b.value),
                    Lt => Value::Bool(a.value < b.value),
                    _ => return None,
                })
            })
        })
    }
}
