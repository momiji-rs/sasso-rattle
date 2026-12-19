impl Evaluator<'_> {
    // Only a raw string can bypass interpolation serialization. Read the
    // current binding on every use. The callbacks only append or clone text
    // and never re-enter the evaluator under a frame borrow.
    #[cfg(read_text)]
    #[inline]
    fn use_string<T>(
        &mut self,
        expr: &Expr,
        consume: impl FnOnce(&Rc<str>) -> T,
    ) -> Result<Option<T>, Error> {
        let Expr::Var { name, hint, .. } = expr else {
            return Ok(None);
        };
        crate::stack::check().map_err(|e| self.finalize_error(e))?;
        let found = self.read_site(name, hint, |v| match v {
            Value::Str(s) => Some(consume(&s.text)),
            _ => None,
        });
        #[cfg(read_counts)]
        crate::probe(
            "string",
            if matches!(found, Some(Some(_))) {
                "hit"
            } else {
                "retry"
            },
            0,
        );
        Ok(found.flatten())
    }
}
