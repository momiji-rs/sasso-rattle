// One definition per bit. Namespaces are separate for functions and variables.
// A bit represents a direct read. In declaration order, dirty bits propagate
// through subsequent expressions before reaching the rule list.
use crate::ast::{Expr, Stmt, VarDecl};

type Mask = u128;

pub(crate) fn ident(s: &str) -> bool {
    !s.is_empty() && s.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'-')
}

#[derive(PartialEq)]
enum Kind {
    Export,
    Variable,
    Function,
}

struct Def {
    text: String,
    name: String,
    kind: Kind,
    reads: Mask,
}

struct Plan {
    module: String,
    defs: Vec<Def>,
    exports: usize,
}

fn literal(e: &Expr) -> bool {
    match e {
        Expr::Number(..) | Expr::Color(_) | Expr::Bool(_) | Expr::Null => true,
        Expr::Ident(t) | Expr::QuotedString(t) => t.as_plain().is_some(),
        _ => false,
    }
}

impl Plan {
    fn binding(&self, name: &str, function: bool) -> Option<Mask> {
        let i = self
            .defs
            .iter()
            .position(|d| (d.kind == Kind::Function) == function && d.name == name)?;
        Some(1 << i)
    }

    fn reads(&self, e: &Expr, param: Option<&str>, depth: usize) -> Option<Mask> {
        if depth >= 32 || stack::check().is_err() {
            return None;
        }
        let read = |e| self.reads(e, param, depth + 1);
        match e {
            Expr::Var { name, .. } if Some(name.as_ref()) == param => Some(0),
            Expr::Var { name, .. } => self.binding(name, false),
            Expr::Paren(e) | Expr::Unary { operand: e, .. } => read(e),
            Expr::Binary { lhs, rhs, .. } => Some(read(lhs)? | read(rhs)?),
            Expr::List { items, .. } => items.iter().try_fold(0, |set, e| Some(set | read(e)?)),
            Expr::Func(f) if f.module.is_none() && f.args.len() == 1 => {
                let arg = &f.args[0];
                if arg.splat || arg.name.is_some() {
                    return None;
                }
                Some(self.binding(&f.name, true)? | read(&arg.value)?)
            }
            _ if literal(e) => Some(0),
            _ => None,
        }
    }

    fn export(&self, v: &VarDecl) -> bool {
        match &v.value {
            Expr::NsVar(n) => n.module == self.module,
            Expr::Func(f) => {
                f.module.as_ref() == Some(&self.module)
                    && f.args
                        .iter()
                        .all(|a| !a.splat && a.name.is_none() && literal(&a.value))
            }
            _ => false,
        }
    }

    fn parse(header: &str, lines: &[&str]) -> Option<Self> {
        if !header.starts_with("@use ") || !header.ends_with(';') || lines.len() > 128 {
            return None;
        }
        let sheet = parser::parse(header).ok()?;
        let [Stmt::Use(u)] = sheet.stmts.as_ref() else {
            return None;
        };
        if u.star || !u.config.is_empty() {
            return None;
        }
        let mut plan = Plan {
            module: u.namespace.clone()?,
            defs: Vec::new(),
            exports: 0,
        };
        for &line in lines {
            let sheet = parser::parse(line).ok()?;
            let (kind, name, reads) = match sheet.stmts.as_ref() {
                [Stmt::VarDecl(v)]
                    if line.ends_with(';')
                        && !v.is_default
                        && !v.is_global
                        && v.namespace.is_none() =>
                {
                    if plan.exports == plan.defs.len() && plan.export(v) {
                        plan.exports += 1;
                        (Kind::Export, v.name.clone(), 0)
                    } else {
                        (
                            Kind::Variable,
                            v.name.clone(),
                            plan.reads(&v.value, None, 0)?,
                        )
                    }
                }
                [Stmt::FunctionDef(f)]
                    if f.params.rest.is_none() && f.name != "if" && !f.name.starts_with("--") =>
                {
                    let [p] = f.params.params.as_ref() else {
                        return None;
                    };
                    let [Stmt::Return(e)] = f.body.as_ref() else {
                        return None;
                    };
                    if p.default.is_some() || !ident(&p.name) {
                        return None;
                    }
                    (
                        Kind::Function,
                        f.name.clone(),
                        plan.reads(e, Some(&p.name), 0)?,
                    )
                }
                _ => return None,
            };
            if !ident(&name) || plan.binding(&name, kind == Kind::Function).is_some() {
                return None;
            }
            plan.defs.push(Def {
                text: line.to_owned(),
                name,
                kind,
                reads,
            });
        }
        Some(plan)
    }

    fn rule(&self, line: &str) -> Option<Mask> {
        if !line.starts_with('.') || !line.ends_with('}') {
            return None;
        }
        let sheet = parser::parse(line).ok()?;
        let [Stmt::Rule(rule)] = sheet.stmts.as_ref() else {
            return None;
        };
        if !ident(rule.selector.as_plain()?.trim().strip_prefix('.')?) {
            return None;
        }
        let mut used = 0;
        for stmt in rule.body.iter() {
            let Stmt::Decl {
                property, value, ..
            } = stmt
            else {
                return None;
            };
            if !ident(property.as_plain()?) {
                return None;
            }
            used |= self.reads(value, None, 0)?;
        }
        Some(used)
    }

    fn same_layout(&self, other: &Self) -> bool {
        self.defs.len() == other.defs.len()
            && self
                .defs
                .iter()
                .zip(&other.defs)
                .all(|(a, b)| a.kind == b.kind && a.name == b.name)
    }
}
