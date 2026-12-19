// Compiled inside eval::memo to reuse the lexical call checker from 07.
impl Evaluator<'_> {
    pub(crate) fn capture_exports(&self, namespace: &str) -> crate::edit::Exports {
        let mut exports = crate::edit::Exports::default();
        let Some(module) = self.used_user_modules.get(namespace) else {
            return exports;
        };
        for name in module.vars.borrow().keys() {
            // The local copy of a forwarded variable can be stale. Follow the
            // same origin chain and slash handling as an ordinary ns.$member.
            if let Ok(value) = self.eval_module_var(namespace, name, Pos::NONE) {
                if let Some(v) = crate::edit::freeze(value) {
                    exports.values.insert(name.clone(), v);
                }
            }
        }
        for (name, f) in module.functions.borrow().iter() {
            if is_private_member(name) || Check::body(f, false).is_none() {
                continue;
            }
            // Only copy text, never the closure, its AST or any scope. Restore
            // the exact built-in aliases used at definition time on replay.
            let mut source = String::new();
            for (alias, builtin) in f.env_modules.used_modules.iter() {
                if !crate::edit::ident(alias) {
                    source.clear();
                    break;
                }
                source.push_str(&format!("@use \"sass:{builtin}\" as {alias};\n"));
            }
            if source.is_empty() && !f.env_modules.used_modules.is_empty() {
                continue;
            }
            source.push_str("@function ");
            source.push_str(&f.def.snapshot_text);
            exports
                .functions
                .insert(name.clone(), (source, f.def.name.clone()));
        }
        exports
    }

    pub(crate) fn replay_export(&mut self, name: &str, args: &[CallArg]) -> Option<Value> {
        let f = self.lookup_function(name)?;
        // Check the freshly parsed definition in its reconstructed environment.
        Check::body(&f, false)?;
        self.call_function(&f, args, None).ok()
    }
}
