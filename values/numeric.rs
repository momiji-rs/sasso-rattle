// Borrow only leaf operands that require no callbacks or side effects.
// A miss leaves the original order and all diagnostics to eval_expr.
use super::*;

impl Evaluator<'_> {
    fn unitless_leaf(&self, expr: &Expr) -> Option<f64> {
        match expr {
            Expr::Number(x, unit) if unit.is_empty() => Some(*x),
            Expr::Var { name, .. } => {
                for frame in self.scopes.iter().rev() {
                    if let Some(v) = frame.borrow().get(name.as_ref()) {
                        return match v {
                            Value::Number(n) if n.is_unitless() => Some(n.value),
                            _ => None,
                        };
                    }
                }
                None
            }
            _ => None,
        }
    }

    pub(super) fn quick_binary(&self, op: BinOp, left: &Expr, right: &Expr) -> Option<Value> {
        use BinOp::*;
        if !matches!(op, Add | Sub | Mul | Mod | Lt | Le | Gt | Ge)
            || !matches!(right, Expr::Var { .. } | Expr::Number(..))
        {
            return None;
        }
        let a = self.unitless_leaf(left)?;
        let b = self.unitless_leaf(right)?;
        #[cfg(numeric_counts)]
        crate::probe("numeric", "unitless", 2);
        let result = match op {
            Add => a + b,
            Sub => a - b,
            Mul => a * b,
            Mod => sass_modulo(a, b),
            Lt => return Some(Value::Bool(a < b)),
            Le => return Some(Value::Bool(a <= b)),
            Gt => return Some(Value::Bool(a > b)),
            Ge => return Some(Value::Bool(a >= b)),
            _ => return None,
        };
        Some(Value::Number(Number::unitless(result)))
    }
}
