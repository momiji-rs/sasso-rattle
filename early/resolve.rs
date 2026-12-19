// A site remembers its first successful target. A guard miss always goes
// through current resolution, without replacing a potentially recursive site.
use super::*;
use crate::ast::FuncCall;
use std::cell::{Cell, OnceCell};
use std::rc::Weak;

#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
enum Mode {
    Base,
    Single,
    Builtin,
    Bound,
    Inline,
    Forward,
}

thread_local! {
    static MODE: Cell<Mode> = const { Cell::new(Mode::Base) };
    static AUDIT: Cell<bool> = const { Cell::new(false) };
}

pub(crate) fn configure(mode: &str) {
    super::reuse::configure("all");
    AUDIT.set(mode.starts_with("audit-"));
    MODE.set(
        match mode.trim_start_matches("audit-").trim_end_matches("-c") {
            "base" => Mode::Base,
            "single" => Mode::Single,
            "builtin" => Mode::Builtin,
            "bound" => Mode::Bound,
            "inline" => Mode::Inline,
            "forward" => Mode::Forward,
            _ => panic!("unknown early mode"),
        },
    );
}

pub(super) fn inline_args() -> bool {
    MODE.get() == Mode::Inline
}

pub(crate) type Slot = OnceCell<Box<Entry>>;
pub(crate) struct Entry {
    // Namespace tables are copy-on-write. Weak handles disallow address
    // reuse and detach on make_mut even with a single strong reference.
    builtins: Weak<HashMap<String, &'static str>>,
    users: Weak<HashMap<String, Rc<Module>>>,
    target: Target,
}

enum Target {
    Builtin(&'static str),
    User(Weak<UserCallable>, u64),
    Forwarded(Rc<(String, String)>, u64),
}

pub(super) enum Resolved {
    Builtin(&'static str),
    User(Rc<UserCallable>),
    Forwarded(Rc<(String, String)>),
}

fn note(event: &str, call: &FuncCall) {
    if AUDIT.get() {
        crate::probe(event, &call.name, call.args.len());
    }
}

impl Evaluator<'_> {
    #[inline]
    pub(super) fn resolve_site(&self, call: &FuncCall, ns: &str) -> Option<Resolved> {
        let mode = MODE.get();
        if mode == Mode::Base
            || self.in_plain_css
            || self.options.source_map
            || self.in_supports_declaration
        {
            return None;
        }
        if let Some(entry) = call.early.get() {
            if entry.builtins.as_ptr() == Rc::as_ptr(&self.used_modules)
                && entry.users.as_ptr() == Rc::as_ptr(&self.used_user_modules)
            {
                match &entry.target {
                    Target::Builtin(owner) => {
                        note("builtin-hit", call);
                        return Some(Resolved::Builtin(owner));
                    }
                    Target::Forwarded(names, version)
                        if *version == self.fn_version && *version != u64::MAX =>
                    {
                        note("forward-hit", call);
                        return Some(Resolved::Forwarded(names.clone()));
                    }
                    Target::User(f, version)
                        if *version == self.fn_version && *version != u64::MAX =>
                    {
                        if let Some(f) = f.upgrade() {
                            note("user-hit", call);
                            return Some(Resolved::User(f));
                        }
                    }
                    _ => {}
                }
            }
            note("invalid", call);
        }
        self.resolve_current(call, ns, mode)
    }

    fn resolve_current(&self, call: &FuncCall, ns: &str, mode: Mode) -> Option<Resolved> {
        let save = |target| {
            if call.early.get().is_none() {
                let _ = call.early.set(Box::new(Entry {
                    builtins: Rc::downgrade(&self.used_modules),
                    users: Rc::downgrade(&self.used_user_modules),
                    target,
                }));
            }
        };
        if let Some(module) = self.used_user_modules.get(ns) {
            if !is_private_member(&call.name) {
                if let Some(f) = module.function(&call.name) {
                    note("user-resolve", call);
                    if mode >= Mode::Bound {
                        save(Target::User(Rc::downgrade(&f), self.fn_version));
                    }
                    return Some(Resolved::User(f));
                }
                if mode == Mode::Forward {
                    if let Some(names) = super::meta::resolve_forwarded_builtin(module, &call.name)
                    {
                        note("forward-resolve", call);
                        let names = Rc::new(names);
                        save(Target::Forwarded(names.clone(), self.fn_version));
                        return Some(Resolved::Forwarded(names));
                    }
                }
            }
            // Fall back for private and missing members and unoptimized exports.
            note("fallback", call);
            return None;
        }
        let owner = *self.used_modules.get(ns)?;
        note("builtin-resolve", call);
        if mode >= Mode::Builtin {
            save(Target::Builtin(owner));
        }
        Some(Resolved::Builtin(owner))
    }

    // The normal call must already have compiled a string template. Retry
    // only side-effect-free reads on a miss. Helpers and module variables
    // remain live through the template renderer's existing guards.
    #[inline(never)]
    pub(super) fn try_template_args(&self, f: &UserCallable, call: &FuncCall) -> Option<Value> {
        if !self.options.functions.is_empty()
            || call.args.len() > 3
            || !matches!(f.template.get(), Some(Some(_)))
            || crate::stack::check().is_err()
        {
            return None;
        }
        let mut values = [Value::Null, Value::Null, Value::Null];
        for (arg, out) in call.args.iter().zip(&mut values) {
            if arg.name.is_some() || arg.splat {
                return None;
            }
            *out = match &arg.value {
                Expr::QuotedString(Template::Lit(t)) | Expr::Ident(Template::Lit(t)) => {
                    Value::Str(SassStr {
                        text: t.clone(),
                        quoted: matches!(arg.value, Expr::QuotedString(_)),
                    })
                }
                Expr::Var { name, hint, .. } => self.read_site(name, hint, |v| match v {
                    Value::Str(_) => Some(v.clone()),
                    _ => None,
                })??,
                _ => return None,
            };
        }
        let value = super::templates::render(f, &values[..call.args.len()])?;
        note("inline", call);
        Some(value)
    }
}
