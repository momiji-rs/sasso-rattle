impl Evaluator<'_> {
    // The plan classifier guarantees a pair of numeric leaves. Accept the
    // same units as dimensional_binary, including its unitless-only modes.
    fn numeric_test(&self, op: BinOp, lhs: &Expr, rhs: &Expr) -> Option<bool> {
        let unitless_only =
            self.options.source_map || self.in_plain_css || self.in_supports_declaration;
        self.read_number(lhs, |a| {
            let b = if a.is_unitless() {
                self.unitless_leaf(rhs)?
            } else {
                if unitless_only || a.has_complex_units() {
                    return None;
                }
                self.read_number(rhs, |b| {
                    (!b.has_complex_units() && a.unit() == b.unit()).then_some(b.value)
                })?
            };
            Some(match op {
                BinOp::Gt => a.value > b,
                BinOp::Ge => a.value >= b,
                BinOp::Lt => a.value < b,
                BinOp::Le => a.value <= b,
                _ => return None,
            })
        })
    }

    // A failed plan has inspected only bindings and syntax. Evaluate the
    // operands once in source order without retrying the same plan.
    fn compare_truth(
        &mut self,
        plan: crate::plan::Plan,
        op: BinOp,
        lhs: &Expr,
        rhs: &Expr,
        pos: Pos,
    ) -> Result<bool, Error> {
        use crate::plan::Plan;
        let fast = match plan {
            Plan::Ordinary => None,
            Plan::Numeric => self.numeric_test(op, lhs, rhs),
            _ => self.boolean_plan(plan, op, lhs, rhs),
        };
        if let Some(answer) = fast {
            #[cfg(branch_counts)]
            crate::probe(
                "branch",
                if plan == Plan::Numeric {
                    "number"
                } else {
                    "other"
                },
                0,
            );
            return Ok(answer);
        }
        #[cfg(branch_counts)]
        crate::probe("branch", "general", 0);
        let l = self.eval_expr(lhs)?;
        let r = self.eval_expr(rhs)?;
        eval_binary(op, l.without_slash(), r.without_slash(), pos)
            .map(|v| v.is_truthy())
            .map_err(|e| self.finalize_error(e))
    }
}
