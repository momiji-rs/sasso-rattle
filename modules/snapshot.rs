// The catalog owns scalars and checked function source. It shares the CSS
// prefix's lifetime and validity checks, but has no dependency on alias text.
#[derive(Default)]
pub(crate) struct Exports {
    pub(crate) values: std::collections::HashMap<String, Value>,
    pub(crate) functions: std::collections::HashMap<String, (String, String)>,
}

impl Exports {
    // The initial binding block ran in the live module. A rejected function
    // could have changed the values that *earlier* assignments observed.
    fn covers(&self, plan: &Plan) -> Option<()> {
        for d in &plan.defs[..plan.exports] {
            let sheet = parser::parse(&d.text).ok()?;
            let [Stmt::VarDecl(v)] = sheet.stmts.as_ref() else {
                return None;
            };
            match &v.value {
                Expr::NsVar(n) if self.values.contains_key(&n.name) => {}
                Expr::Func(f) if self.functions.contains_key(&f.name) => {}
                _ => return None,
            }
        }
        Some(())
    }

    fn bind(&self, session: &Session<'_>, old: &State, plan: &Plan) -> Option<Vec<Value>> {
        self.covers(&old.plan)?;
        let mut values = Vec::with_capacity(plan.exports);
        for (i, d) in plan.defs[..plan.exports].iter().enumerate() {
            let sheet = parser::parse(&d.text).ok()?;
            let [Stmt::VarDecl(v)] = sheet.stmts.as_ref() else {
                return None;
            };
            let value = match &v.value {
                Expr::NsVar(n) => self.values.get(&n.name)?.clone(),
                Expr::Func(call) => {
                    let (source, name) = self.functions.get(&call.name)?;
                    if i < old.plan.exports && old.plan.defs[i].text == d.text {
                        old.library.bindings[i].clone()
                    } else {
                        session.evaluate(
                            source,
                            &FsImporter::new(Vec::new()),
                            None,
                            |ev, out| {
                                if !out.is_empty() {
                                    return None;
                                }
                                let result = ev.replay_export(name, &call.args)?;
                                let _system = arena::pause();
                                freeze(result)
                            },
                        )?
                    }
                }
                _ => return None,
            };
            values.push(value);
        }
        Some(values)
    }
}
