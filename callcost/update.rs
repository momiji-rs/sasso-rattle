// A hint is only valid for the entire RHS of an ordinary local assignment.
// Use the existing resolver, argument evaluator and error finalization. A
// nested call does not inherit this hint, even at a recursive call site.
#[cfg(set_reuse)]
impl Evaluator<'_> {
    fn local_update(&mut self, v: &VarDecl) -> Option<Result<Value, Error>> {
        let Expr::Func(f) = &v.value else { return None };
        if f.name != "set" || v.is_global || v.is_default || self.scopes.len() < 2 {
            return None;
        }
        let [first, _, _] = f.args.as_ref() else {
            return None;
        };
        let Expr::Var { name, .. } = &first.value else {
            return None;
        };
        if name.as_ref() != v.name || f.args.iter().any(|a| a.splat || a.name.is_some()) {
            return None;
        }
        let ns = f.module.as_deref()?;
        if !matches!(
            self.resolve_site(f, ns),
            Some(early::Resolved::Builtin("map"))
        ) {
            return None;
        }
        Some(
            crate::stack::check()
                .and_then(|()| {
                    self.eval_builtin_module_call(
                        "map",
                        "set",
                        &f.args,
                        f.pos,
                        f.length,
                        Some(name),
                    )
                })
                .map_err(|e| self.finalize_error(e)),
        )
    }
}
