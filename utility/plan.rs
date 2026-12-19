// Second region: two row-dependent declarations, one conditional, then
// consecutive reads from the same map. The branch body is unrestricted.
struct Region<'a> {
    first: &'a VarDecl,
    second: &'a VarDecl,
    condition: &'a Expr,
    slots: Vec<(&'a str, Value)>,
    fixed: Option<SassStr>,
}

impl<'a> Plan<'a> {
    fn valid(&self, ev: &Evaluator<'_>) -> bool {
        self.version == ev.fn_version
            && ev.star_modules.is_empty()
            && ev.star_user_modules.is_empty()
            && matches!(ev.lookup(self.input), Some(Value::Map(m))
                if Rc::ptr_eq(&m.entries, &self.map.entries))
    }

    fn read(&self, ev: &Evaluator<'_>, expr: &Expr) -> bool {
        matches!(expr, Expr::Func(c) if c.name == "map-get" && c.args.len() == 2
            && matches!(&c.args[0].value, Expr::Var { name, .. } if name.as_ref() == self.input)
            && matches!(&c.args[1].value, Expr::Ident(t) | Expr::QuotedString(t) if t.as_plain().is_some())
            && self.pure(ev, expr, 0))
    }

    // Only reads of the updated string and replayed prefix slots are allowed.
    fn invariant(&self, ev: &Evaluator<'_>, expr: &Expr, name: &str, depth: u8) -> bool {
        if depth >= 16 || crate::stack::check().is_err() {
            return false;
        }
        let safe = |x| self.invariant(ev, x, name, depth + 1);
        match expr {
            Expr::Var { name: n, .. } => n.as_ref() == name || self.local(n),
            Expr::Number(_, unit) => unit.is_empty(),
            Expr::Ident(t) | Expr::QuotedString(t) => t.as_plain().is_some(),
            Expr::Paren(x) => safe(x),
            Expr::Binary {
                lhs,
                rhs,
                op: BinOp::And | BinOp::Eq,
                ..
            } => safe(lhs) && safe(rhs),
            Expr::Func(c) => {
                c.module.is_none()
                    && matches!(
                        (c.name.as_str(), c.args.len()),
                        ("if", 3) | ("str-slice", 2 | 3)
                    )
                    && ev.lookup_function(&c.name).is_none()
                    && c.args
                        .iter()
                        .all(|a| !a.splat && a.name.is_none() && safe(&a.value))
            }
            _ => false,
        }
    }

    fn region(&self, ev: &Evaluator<'_>, e: &'a EachStmt) -> Option<Region<'a>> {
        let [Stmt::VarDecl(first), Stmt::VarDecl(second), Stmt::If(branches), rest @ ..] =
            &e.body[self.len..]
        else {
            return None;
        };
        let ordinary = |v: &VarDecl| !v.is_global && !v.is_default && v.namespace.is_none();
        if branches.len() != 1 || !ordinary(first) || !ordinary(second) {
            return None;
        }
        let condition = branches[0].cond.as_ref()?;
        if !self.read(ev, condition) {
            return None;
        }
        let mut slots = Vec::new();
        for stmt in rest.iter().take(8) {
            let Stmt::VarDecl(v) = stmt else { break };
            if !ordinary(v)
                || !self.read(ev, &v.value)
                || e.vars.contains(&v.name)
                || v.name == first.name
                || v.name == second.name
                || self.local(&v.name)
                || ev.scopes.iter().any(|s| s.borrow().contains_key(&v.name))
                || slots.iter().any(|(key, _)| *key == v.name.as_str())
            {
                break;
            }
            slots.push((v.name.as_str(), Value::Null));
        }
        if slots.is_empty() {
            return None;
        }
        let fixed = if cfg!(utility_stable)
            && !self.local(&first.name)
            && first.name != self.input
            && !e.vars.contains(&first.name)
            && self.invariant(ev, &first.value, &first.name, 0)
        {
            match ev.lookup(&first.name) {
                Some(Value::Str(s)) => Some(s),
                _ => None,
            }
        } else {
            None
        };
        Some(Region {
            first,
            second,
            condition,
            slots,
            fixed,
        })
    }

    pub(super) fn run(
        mut self,
        ev: &mut Evaluator<'_>,
        e: &'a EachStmt,
        items: &Value,
        span: VarSpan,
        parents: &[String],
        sink: &mut Sink<'_>,
    ) -> Result<(), Error> {
        let mut region = if cfg!(utility_split) {
            self.region(ev, e)
        } else {
            None
        };
        let mut active = true;
        for i in 0..control_flow::each_len(items) {
            ev.bind_each(&e.vars, items, i, span);
            if i == 0 {
                ev.exec(&e.body[..self.len], parents, sink)?;
                self.capture(ev);
            } else if !active || !self.replay(ev) {
                active = false;
                ev.exec(&e.body, parents, sink)?;
                continue;
            }
            let mut offset = self.len;
            if let Some(r) = &mut region {
                let unchanged = |ev: &Evaluator<'_>| {
                    r.fixed.as_ref().is_some_and(
                        |s| matches!(ev.lookup(&r.first.name), Some(Value::Str(t)) if &t == s),
                    )
                };
                if i > 0 && unchanged(ev) {
                    #[cfg(utility_counts)]
                    crate::probe("update", "skip", 0);
                } else {
                    ev.apply_var(r.first)?;
                    // A changing string (e.g. stripping one '-' per row) is
                    // never a fixed point merely because its inputs are pure.
                    if i > 0 || !unchanged(ev) {
                        r.fixed = None;
                    }
                }
                ev.apply_var(r.second)?;
                offset += 2;
                // Either declaration may have called a user function. Resume
                // at the conditional, never re-run the dynamic declarations.
                if !self.valid(ev) {
                    #[cfg(utility_counts)]
                    crate::probe("second", "invalid", 0);
                    active = false;
                    region = None;
                } else if i == 0 && ev.eval_expr(r.condition)?.is_truthy() {
                    #[cfg(utility_counts)]
                    crate::probe("second", "taken", 0);
                    let Stmt::If(branches) = &e.body[offset] else {
                        unreachable!()
                    };
                    ev.push_scope(true);
                    let result = ev.exec(&branches[0].body, parents, sink);
                    ev.pop_scope();
                    result?;
                    offset += 1;
                    region = None;
                } else {
                    offset += 1;
                    if i == 0 {
                        ev.exec(&e.body[offset..offset + r.slots.len()], parents, sink)?;
                        for (name, value) in &mut r.slots {
                            *value = ev.lookup(name).expect("unconditional map read");
                        }
                        #[cfg(utility_counts)]
                        crate::probe("second", "capture", r.slots.len());
                    } else {
                        #[cfg(utility_counts)]
                        crate::probe("second", "replay", r.slots.len());
                        for (name, value) in &r.slots {
                            ev.assign(name, value.clone(), VarSpan::default());
                        }
                    }
                    offset += r.slots.len();
                }
            }
            ev.exec(&e.body[offset..], parents, sink)?;
        }
        Ok(())
    }
}
