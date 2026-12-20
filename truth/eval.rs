impl Evaluator<'_> {
    // Called only when no caller can observe the selected value. Sass treats
    // zero, empty strings, empty lists and both forms of a quotient as true.
    pub(super) fn eval_truth(&mut self, expr: &Expr) -> Result<bool, Error> {
        #[cfg(truth_counts)]
        crate::probe("test", shape(expr), 0);
        match expr {
            // Grouping drops a slash spelling. Both representations are truthy.
            #[cfg(group_truth)]
            Expr::Paren(inner) => {
                crate::stack::check().map_err(|e| self.finalize_error(e))?;
                return self.eval_truth(inner);
            }
            Expr::Var { name, hint, .. } => {
                crate::stack::check().map_err(|e| self.finalize_error(e))?;
                if let Some(answer) = self.read_site(name, hint, Value::is_truthy) {
                    #[cfg(truth_counts)]
                    crate::probe("borrow", "test", usize::from(answer));
                    return Ok(answer);
                }
                // Star modules and undefined names need normal resolution.
            }
            Expr::Bool(_)
            | Expr::Null
            | Expr::Number(..)
            | Expr::Color(_)
            | Expr::Ident(Template::Lit(_))
            | Expr::QuotedString(Template::Lit(_)) => {
                crate::stack::check().map_err(|e| self.finalize_error(e))?;
                return Ok(!matches!(expr, Expr::Bool(false) | Expr::Null));
            }
            Expr::Unary {
                op: UnOp::Not,
                operand,
            } => {
                crate::stack::check().map_err(|e| self.finalize_error(e))?;
                return Ok(!self.eval_truth(operand)?);
            }
            Expr::Binary {
                op: op @ (BinOp::And | BinOp::Or),
                lhs,
                rhs,
                ..
            } => {
                crate::stack::check().map_err(|e| self.finalize_error(e))?;
                let left = self.eval_truth(lhs)?;
                #[cfg(truth_counts)]
                observe("predicate", *op, lhs, rhs, left);
                return if left == matches!(op, BinOp::And) {
                    self.eval_truth(rhs)
                } else {
                    Ok(left)
                };
            }
            _ => {}
        }
        Ok(self.eval_expr(expr)?.is_truthy())
    }

    // In a value context a short circuit must return the exact left value.
    // Never hold a frame borrow across the evaluation of a right operand.
    #[cfg(select_left)]
    fn select_left(
        &mut self,
        name: &str,
        hint: &std::cell::Cell<u16>,
        and: bool,
    ) -> Result<Option<Option<Value>>, Error> {
        crate::stack::check().map_err(|e| self.finalize_error(e))?;
        Ok(self.read_site(name, hint, |value| {
            let keep = value.is_truthy() != and;
            #[cfg(truth_counts)]
            crate::probe("borrow", "select", usize::from(keep));
            keep.then(|| value.read_binding())
        }))
    }
}

#[cfg(truth_counts)]
fn shape(expr: &Expr) -> &'static str {
    match expr {
        Expr::Var { .. } => "variable",
        Expr::NsVar(_) => "module",
        Expr::Paren(_) => "group",
        Expr::Func(_) => "call",
        Expr::Binary {
            op: BinOp::And | BinOp::Or,
            ..
        } => "logic",
        Expr::Binary {
            op: BinOp::Eq | BinOp::Neq,
            ..
        } => "equality",
        Expr::Binary { .. } => "binary",
        Expr::Unary { op: UnOp::Not, .. } => "not",
        Expr::Bool(_)
        | Expr::Null
        | Expr::Number(..)
        | Expr::Color(_)
        | Expr::Ident(Template::Lit(_))
        | Expr::QuotedString(Template::Lit(_)) => "literal",
        _ => "other",
    }
}

#[cfg(truth_counts)]
fn observe(context: &str, op: BinOp, lhs: &Expr, rhs: &Expr, left: bool) {
    let and = match op {
        BinOp::And => true,
        BinOp::Or => false,
        _ => return,
    };
    let take_right = usize::from(and == left);
    crate::probe(context, if and { "and" } else { "or" }, take_right);
    crate::probe(context, shape(lhs), take_right);
    if take_right == 1 {
        crate::probe(context, shape(rhs), 2);
    }
}
