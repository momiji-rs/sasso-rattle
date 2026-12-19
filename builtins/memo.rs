// The cache belongs to a lexical closure, never to a name or a process.
// Keep exact input representations. Sass equality is fuzzy for numbers and
// ignores authored color spelling, neither of which is suitable as a key.
use super::*;
use crate::value::Color;
use std::rc::Weak;

#[derive(Hash, PartialEq, Eq)]
pub(super) struct Key {
    channels: [u64; 4],
    repr: Option<Rc<str>>,
    modern: Option<(u8, [Option<u64>; 3], Option<u64>)>,
}

impl From<&Color> for Key {
    fn from(c: &Color) -> Self {
        Self {
            channels: [c.r, c.g, c.b, c.a].map(f64::to_bits),
            repr: c.repr.clone(),
            modern: c.modern.as_ref().map(|m| {
                (
                    m.space as u8,
                    m.channels.map(|v| v.map(f64::to_bits)),
                    m.alpha.map(f64::to_bits),
                )
            }),
        }
    }
}

pub(super) struct Cache {
    dependencies: Vec<(String, Weak<UserCallable>)>,
    values: RefCell<HashMap<Key, Number>>,
}

pub(super) type Memo = std::cell::OnceCell<Option<Box<Cache>>>;

fn lookup(f: &UserCallable, key: &str) -> Option<Rc<UserCallable>> {
    f.env_fns
        .iter()
        .rev()
        .flatten()
        .find_map(|frame| frame.borrow().get(key).cloned())
}

// Accept a deliberately small language with local bindings and known,
// deterministic module operations. A helper is checked in its own captured
// environment. Only one level of helpers is accepted, excluding recursion.
struct Check<'a> {
    owner: &'a UserCallable,
    locals: Vec<&'a str>,
    helpers: bool,
    dependencies: Vec<(String, Weak<UserCallable>)>,
}

impl<'a> Check<'a> {
    fn body(f: &'a UserCallable, helpers: bool) -> Option<Self> {
        let params = &f.def.params;
        if f.env.len() != 1
            || params.rest.is_some()
            || params.params.iter().any(|p| p.default.is_some())
        {
            return None;
        }
        let mut check = Self {
            owner: f,
            locals: params.params.iter().map(|p| p.name.as_ref()).collect(),
            helpers,
            dependencies: Vec::new(),
        };
        check.block(&f.def.body, 0)?;
        Some(check)
    }

    fn expr(&mut self, e: &'a Expr, d: u8) -> Option<()> {
        if d > 32 || crate::stack::check().is_err() {
            return None;
        }
        match e {
            Expr::Number(..) | Expr::Bool(_) | Expr::Null | Expr::Color(_) => {}
            Expr::Ident(t) | Expr::QuotedString(t) if t.as_plain().is_some() => {}
            Expr::Var { name, .. } if self.locals.contains(&name.as_ref()) => {}
            Expr::Paren(e) | Expr::Unary { operand: e, .. } => self.expr(e, d + 1)?,
            Expr::Binary { lhs, rhs, .. } => {
                self.expr(lhs, d + 1)?;
                self.expr(rhs, d + 1)?;
            }
            Expr::Map(items) => {
                for (k, v) in items.iter() {
                    self.expr(k, d + 1)?;
                    self.expr(v, d + 1)?;
                }
            }
            Expr::Func(call) => {
                if let Some(ns) = &call.module {
                    let env = &self.owner.env_modules;
                    if env.used_user_modules.contains_key(ns) {
                        return None;
                    }
                    match (*env.used_modules.get(ns)?, call.name.as_str()) {
                        ("math", "div")
                        | ("meta", "type-of")
                        | ("color", "channel")
                        | ("map", "merge" | "get" | "has-key") => {}
                        _ => return None,
                    }
                } else {
                    let facts = crate::ast::CallFacts::of(&call.name);
                    if !self.helpers || facts.is_if || facts.dashed {
                        return None;
                    }
                    let name = normalize_arg_name(&call.name);
                    let helper = lookup(self.owner, &name)?;
                    Check::body(&helper, false)?;
                    self.dependencies
                        .push((name.into_owned(), Rc::downgrade(&helper)));
                }
                for arg in call.args.iter() {
                    if arg.splat {
                        return None;
                    }
                    self.expr(&arg.value, d + 1)?;
                }
            }
            _ => return None,
        }
        Some(())
    }

    fn block(&mut self, stmts: &'a [Stmt], d: u8) -> Option<()> {
        if d > 32 || crate::stack::check().is_err() {
            return None;
        }
        for stmt in stmts {
            let saved = self.locals.len();
            match stmt {
                Stmt::Comment(..) => {}
                Stmt::VarDecl(v) if !v.is_default && !v.is_global && v.namespace.is_none() => {
                    self.expr(&v.value, d + 1)?;
                    self.locals.push(&v.name);
                    continue;
                }
                Stmt::Return(e) => self.expr(e, d + 1)?,
                Stmt::If(branches) => {
                    for b in branches.iter() {
                        if let Some(cond) = &b.cond {
                            self.expr(cond, d + 1)?;
                        }
                        self.block(&b.body, d + 1)?;
                        self.locals.truncate(saved);
                    }
                }
                Stmt::Each(e) => {
                    self.expr(&e.list, d + 1)?;
                    self.locals.extend(e.vars.iter().map(String::as_str));
                    self.block(&e.body, d + 1)?;
                }
                Stmt::For(f) => {
                    self.expr(&f.from, d + 1)?;
                    self.expr(&f.to, d + 1)?;
                    self.locals.push(&f.var);
                    self.block(&f.body, d + 1)?;
                }
                _ => return None,
            }
            self.locals.truncate(saved);
        }
        Some(())
    }
}

pub(super) fn prepare<'a>(f: &'a UserCallable, args: &EvaledArgs) -> Option<(&'a Cache, Key)> {
    let [Value::Color(color)] = args.0.as_slice() else {
        return None;
    };
    if !args.1.is_empty() || f.def.params.params.len() != 1 {
        return None;
    }
    #[cfg(call_counts)]
    crate::probe("candidate", &f.def.name, 1);
    let cache = f
        .memo
        .get_or_init(|| {
            let check = Check::body(f, true)?;
            Some(Box::new(Cache {
                dependencies: check.dependencies,
                values: RefCell::default(),
            }))
        })
        .as_deref()?;
    // Lexical function frames are live. A later redefinition invalidates
    // any previous analysis, even with the same name and arity.
    for (name, original) in &cache.dependencies {
        if !Rc::ptr_eq(&lookup(f, name)?, &original.upgrade()?) {
            return None;
        }
    }
    #[cfg(call_counts)]
    crate::probe("eligible", &f.def.name, 1);
    Some((cache, Key::from(color)))
}

impl Cache {
    pub(super) fn get(&self, key: &Key) -> Option<Value> {
        self.values.borrow().get(key).cloned().map(Value::Number)
    }

    pub(super) fn store(&self, key: Key, value: &Value) {
        if let Value::Number(n) = value {
            let mut values = self.values.borrow_mut();
            if values.len() < 256 {
                values.insert(key, n.clone());
            }
        }
    }
}
