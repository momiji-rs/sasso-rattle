impl Evaluator<'_> {
    // 'filter' keeps the previous dynamic matcher for every candidate.
    // The direct build jumps to a single operation and rechecks dynamic facts.
    #[inline]
    pub(super) fn execute_plan(
        &mut self,
        plan: crate::plan::Plan,
        op: BinOp,
        lhs: &Expr,
        rhs: &Expr,
    ) -> Option<Value> {
        use crate::plan::Plan;
        if plan == Plan::Ordinary {
            return None;
        }
        if cfg!(filter) {
            return self
                .quick_binary(op, lhs, rhs)
                .or_else(|| self.fuse_binary(op, lhs, rhs));
        }
        if plan == Plan::Numeric {
            return self.quick_binary(op, lhs, rhs);
        }
        let flags = ENABLED.get();
        if self.options.source_map || self.in_plain_css || self.in_supports_declaration {
            return None;
        }
        let equal = match plan {
            Plan::Leaf if flags & LEAF != 0 => {
                let result = self.direct_eq(lhs, rhs)?;
                note("leaf");
                result
            }
            Plan::Type if flags & TYPE != 0 => {
                let Expr::Func(f) = lhs else { return None };
                let result = self.type_eq(f, rhs)?;
                note("type");
                result
            }
            Plan::Predicate if flags & PREDICATE != 0 => {
                let (Expr::Func(f), Expr::Bool(expected)) = (lhs, rhs) else {
                    return None;
                };
                let Value::Bool(found) = self.map_op(f)? else {
                    return None;
                };
                note("predicate");
                found == *expected
            }
            Plan::Channel if flags & CHANNEL != 0 => {
                let (Expr::Func(a), Expr::Func(b)) = (lhs, rhs) else {
                    return None;
                };
                self.module_is(a, "color")?;
                self.module_is(b, "color")?;
                let (space, index, x) = self.channel_operand(a)?;
                let (other, i, y) = self.channel_operand(b)?;
                if space != other || index != i {
                    return None;
                }
                note("channel");
                return Some(Value::Bool(match op {
                    BinOp::Gt => x > y,
                    BinOp::Lt => x < y,
                    BinOp::Ge => x >= y,
                    _ => x <= y,
                }));
            }
            Plan::Product if flags & PRODUCT != 0 => return self.product_get(lhs, rhs),
            _ => return None,
        };
        Some(Value::Bool(equal ^ matches!(op, BinOp::Neq)))
    }
}
