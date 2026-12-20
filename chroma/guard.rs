// Restrict the new cache to interpreted calls with exact positional colors.
// A successful miss observes the original deprecations before any reuse.
// Every permitted builtin deduplicates its warnings by location and message.
use super::*;
use crate::value::ListSep;
use std::cell::OnceCell;
use std::rc::Weak;

pub(super) type Slot = OnceCell<RefCell<Option<Box<Cache>>>>;
type Key = (memo::Key, Option<memo::Key>);
pub(super) struct Cache {
    guard: Guard,
    values: HashMap<Key, Number>,
}

struct Table {
    name: String,
    items: Weak<[Value]>,
    sep: ListSep,
    bracketed: bool,
}

struct Helper {
    name: String,
    target: Weak<UserCallable>,
    guard: Guard,
}

#[derive(Default)]
struct Guard {
    tables: Vec<Table>,
    builtins: Vec<String>,
    helpers: Vec<Helper>,
}

impl Guard {
    fn current(&self, f: &UserCallable) -> bool {
        let vars = f.env[0].borrow();
        for t in &self.tables {
            let Some(Value::List(v)) = vars.get(&t.name) else {
                count("list", f);
                return false;
            };
            if v.keywords.is_some()
                || v.sep != t.sep
                || v.bracketed != t.bracketed
                || !std::ptr::eq(t.items.as_ptr(), Rc::as_ptr(&v.items))
            {
                count("list", f);
                return false;
            }
        }
        for name in &self.builtins {
            if memo::lookup(f, name).is_some() {
                count("shadow", f);
                return false;
            }
        }
        for h in &self.helpers {
            let Some(now) = memo::lookup(f, &h.name) else {
                return false;
            };
            if h.target.as_ptr() != Rc::as_ptr(&now) {
                #[cfg(chroma_counts)]
                crate::probe("helper", &h.name, 0);
                return false;
            }
            if !h.guard.current(&now) {
                return false;
            }
        }
        true
    }
}

struct Check<'a> {
    owner: &'a UserCallable,
    locals: Vec<&'a str>,
    guard: Guard,
    depth: u8,
}

impl<'a> Check<'a> {
    fn analyze(f: &'a UserCallable, depth: u8) -> Option<Guard> {
        let params = &f.def.params;
        if depth > 2
            || crate::stack::check().is_err()
            || f.env.len() != 1
            || params.rest.is_some()
            || !f.env_modules.star_modules.is_empty()
            || !f.env_modules.star_user_modules.is_empty()
        {
            return None;
        }
        // The caller supplies every root argument. Helpers may use defaults.
        if depth != 0
            && params
                .params
                .iter()
                .any(|p| !matches!(&p.default, None | Some(Expr::Number(..))))
        {
            return None;
        }
        let mut c = Self {
            owner: f,
            locals: params.params.iter().map(|p| p.name.as_ref()).collect(),
            guard: Guard::default(),
            depth,
        };
        c.block(&f.def.body, 0)?;
        Some(c.guard)
    }

    fn external(&mut self, name: &str) -> Option<()> {
        let env = self.owner.env[0].borrow();
        let Value::List(list) = env.get(name)? else {
            return None;
        };
        if list.keywords.is_some() || !list.items.iter().all(|v| matches!(v, Value::Number(_))) {
            return None;
        }
        self.guard.tables.push(Table {
            name: name.to_string(),
            items: Rc::downgrade(&list.items),
            sep: list.sep,
            bracketed: list.bracketed,
        });
        Some(())
    }

    fn call(&mut self, name: &str) -> Option<()> {
        let name = normalize_arg_name(name);
        if name == "if"
            || self.guard.builtins.iter().any(|n| n == &name)
            || self.guard.helpers.iter().any(|h| h.name == name)
        {
            return Some(());
        }
        if let Some(helper) = memo::lookup(self.owner, &name) {
            if self.guard.helpers.len() >= 4 {
                return None;
            }
            self.guard.helpers.push(Helper {
                name: name.into_owned(),
                target: Rc::downgrade(&helper),
                guard: Check::analyze(&helper, self.depth + 1)?,
            });
        } else if matches!(
            name.as_ref(),
            "red"
                | "green"
                | "blue"
                | "map-get"
                | "map-merge"
                | "map-has-key"
                | "abs"
                | "unit"
                | "nth"
                | "rgba"
                | "opacity"
                | "mix"
        ) {
            self.guard.builtins.push(name.into_owned());
        } else {
            return None;
        }
        Some(())
    }

    fn expr(&mut self, e: &'a Expr, d: u8) -> Option<()> {
        if d > 32 || crate::stack::check().is_err() {
            return None;
        }
        match e {
            Expr::Number(..) | Expr::Bool(_) | Expr::Null | Expr::Color(_) => {}
            Expr::Ident(t) | Expr::QuotedString(t) if t.as_plain().is_some() => {}
            Expr::Var { name, .. } => {
                if !self.locals.contains(&name.as_ref()) {
                    self.external(name)?;
                }
            }
            Expr::Paren(e) | Expr::Unary { operand: e, .. } => self.expr(e, d + 1)?,
            Expr::Binary { lhs, rhs, .. } => {
                self.expr(lhs, d + 1)?;
                self.expr(rhs, d + 1)?;
            }
            Expr::Map(items, _) => {
                for (k, v) in items.iter() {
                    self.expr(k, d + 1)?;
                    self.expr(v, d + 1)?;
                }
            }
            Expr::Func(c) if c.module.is_none() => {
                self.call(&c.name)?;
                for a in c.args.iter() {
                    if a.splat || a.name.is_some() {
                        return None;
                    }
                    self.expr(&a.value, d + 1)?;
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
                Stmt::Return(e) | Stmt::Error { value: e, .. } => self.expr(e, d + 1)?,
                Stmt::If(branches) => {
                    for b in branches.iter() {
                        if let Some(cond) = &b.cond {
                            self.expr(cond, d + 1)?;
                        }
                        self.block(&b.body, d + 1)?;
                        self.locals.truncate(saved);
                    }
                }
                Stmt::While { cond, body, .. } => {
                    self.expr(cond, d + 1)?;
                    self.block(body, d + 1)?;
                }
                Stmt::Each(e) => {
                    self.expr(&e.list, d + 1)?;
                    self.locals.extend(e.vars.iter().map(String::as_str));
                    self.block(&e.body, d + 1)?;
                }
                _ => return None,
            }
            self.locals.truncate(saved);
        }
        Some(())
    }
}

pub(super) enum Lookup {
    Skip,
    Hit(Number),
    Miss(Box<Key>),
}

fn count(_event: &str, _f: &UserCallable) {
    #[cfg(chroma_counts)]
    crate::probe(_event, &_f.def.name, 0);
}

pub(super) fn lookup(ev: &Evaluator<'_>, f: &UserCallable, args: &EvaledArgs) -> Lookup {
    let [Value::Color(c), rest @ ..] = &args.0[..] else {
        return Lookup::Skip;
    };
    let second: Option<&crate::value::Color> = match rest {
        [] => None,
        #[cfg(color_pairs)]
        [Value::Color(b)] => Some(b.as_ref()),
        _ => return Lookup::Skip,
    };
    if ev.options.source_map
        || ev.in_plain_css
        || ev.in_supports_declaration
        || ev.options.warn.is_some()
        || ev.options.quiet_deps.is_some()
        || !ev.options.functions.is_empty()
        || !args.1.is_empty()
        || args.0.len() != f.def.params.params.len()
    {
        return Lookup::Skip;
    }
    let analyze = || {
        let guard = Check::analyze(f, 0)?;
        Some(Box::new(Cache {
            guard,
            values: HashMap::default(),
        }))
    };
    let slot = f.chroma.get_or_init(|| RefCell::new(analyze()));
    let mut state = slot.borrow_mut();
    if state.as_ref().is_some_and(|cache| !cache.guard.current(f)) {
        count("stale", f);
        if !cfg!(refresh_colors) {
            return Lookup::Skip;
        }
        // Drop all entries on a dependency change. An unsupported replacement
        // disables caching for the rest of the closure's lifetime.
        *state = analyze();
    }
    let Some(cache) = state.as_ref() else {
        count("skip", f);
        return Lookup::Skip;
    };
    let key = (memo::Key::from(c.as_ref()), second.map(memo::Key::from));
    let values = &cache.values;
    if let Some(n) = values.get(&key) {
        count("hits", f);
        Lookup::Hit(n.clone())
    } else if values.len() >= 256 {
        count("full", f);
        Lookup::Skip
    } else {
        count("miss", f);
        Lookup::Miss(Box::new(key))
    }
}

impl Lookup {
    pub(super) fn finish(self, f: &UserCallable, v: &Value) {
        if let (Self::Miss(key), Value::Number(n)) = (self, v) {
            let mut state = f.chroma.get().unwrap().borrow_mut();
            let cache = state.as_mut().unwrap();
            cache.values.insert(*key, n.clone());
            count("stored", f);
        }
    }
}
