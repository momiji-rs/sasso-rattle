impl Evaluator<'_> {
    // A successful left test can branch straight to the right child. Once the
    // left side is known, no parent frame is needed to use the right answer.
    pub(super) fn eval_truth(&mut self, mut expr: &Expr) -> Result<bool, Error> {
        loop {
            match expr {
                Expr::Paren(inner) => {
                    crate::stack::check().map_err(|e| self.finalize_error(e))?;
                    #[cfg(branch_counts)]
                    crate::probe("jump", "group", 0);
                    expr = inner;
                }
                Expr::Binary {
                    op: op @ (BinOp::And | BinOp::Or),
                    lhs,
                    rhs,
                    ..
                } => {
                    crate::stack::check().map_err(|e| self.finalize_error(e))?;
                    let left = self.eval_truth(lhs)?;
                    if left != matches!(op, BinOp::And) {
                        #[cfg(branch_counts)]
                        crate::probe("jump", "skip", 0);
                        return Ok(left);
                    }
                    #[cfg(branch_counts)]
                    crate::probe("jump", "right", 0);
                    expr = rhs;
                }
                _ => return self.test_atom(expr),
            }
        }
    }
}
