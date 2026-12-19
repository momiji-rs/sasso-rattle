impl Evaluator<'_> {
    // A resolved leaf cannot recurse or invoke a host function. Keep the
    // existing evaluator responsible for star imports, diagnostics and any
    // template containing an expression. Never retain a value across reads.
    #[cfg(any(argument_leaves, all_leaves))]
    #[inline]
    fn resolved_leaf(&self, expr: &Expr) -> Option<Value> {
        match expr {
            Expr::Number(n, unit) => Some(Value::Number(Number::with_shared_unit(*n, unit))),
            Expr::Bool(b) => Some(Value::Bool(*b)),
            Expr::Null => Some(Value::Null),
            Expr::Ident(Template::Lit(text)) | Expr::QuotedString(Template::Lit(text)) => {
                Some(Value::Str(SassStr {
                    text: Rc::clone(text),
                    quoted: matches!(expr, Expr::QuotedString(_)),
                }))
            }
            Expr::Var { name, hint, .. } => self
                .read_site(name, hint, Value::clone)
                .map(Value::without_slash),
            _ => None,
        }
    }

    #[inline]
    pub(super) fn argument_value(
        &mut self,
        expr: &Expr,
        site: &'static str,
    ) -> Result<Value, Error> {
        #[cfg(argument_counts)]
        {
            let kind = match expr {
                Expr::Var { .. } => "variable",
                Expr::Number(..) => "number",
                Expr::Bool(_) | Expr::Null => "scalar",
                Expr::Ident(Template::Lit(_)) | Expr::QuotedString(Template::Lit(_)) => "text",
                Expr::Ident(_) | Expr::QuotedString(_) => "template",
                Expr::Func(_) => "call",
                _ => "other",
            };
            crate::probe(site, kind, 0);
        }
        #[cfg(not(argument_counts))]
        let _ = site;
        #[cfg(argument_leaves)]
        if let Some(v) = self.resolved_leaf(expr) {
            crate::stack::check().map_err(|e| self.finalize_error(e))?;
            return Ok(v);
        }
        self.eval_expr(expr)
    }
}
