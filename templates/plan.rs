// A one-pass string builder for a restricted family of Sass functions.
// Each lexical closure owns its own plan. No value survives a compile.
use super::*;
use std::rc::Weak;

pub(super) type Slot = std::cell::OnceCell<Option<Box<Plan>>>;

enum Piece {
    Text(Rc<str>),
    Argument(usize),
    Member(Weak<Module>, String),
}

struct Wrapper {
    name: String,
    target: Weak<UserCallable>,
}

pub(super) struct Plan {
    pieces: Vec<Piece>,
    defaults: Vec<Option<String>>,
    wrapper: Option<Wrapper>,
    quoted: bool,
    capacity: usize,
}

fn lookup(owner: &UserCallable, name: &str) -> Option<Rc<UserCallable>> {
    owner
        .env_fns
        .iter()
        .rev()
        .flatten()
        .find_map(|f| f.borrow().get(name).cloned())
}

fn interpolates(e: &Expr, name: &str) -> bool {
    let inner = match e {
        Expr::Interp(inner) => inner.as_ref(),
        Expr::Ident(Template::Parts(parts)) => {
            let [TplPiece::Interp(inner)] = &**parts else {
                return false;
            };
            inner.as_ref()
        }
        _ => return false,
    };
    matches!(inner, Expr::Var { name: v, .. } if v.as_ref() == name)
}

impl Plan {
    fn compile(owner: &UserCallable) -> Option<Box<Self>> {
        let params = &owner.def.params;
        if params.rest.is_some() || params.params.is_empty() || params.params.len() > 8 {
            return None;
        }
        let mut slots = Vec::new();
        let mut defaults = Vec::new();
        for p in &params.params {
            if slots.contains(&p.name.as_ref()) {
                return None;
            }
            slots.push(p.name.as_ref());
            defaults.push(match &p.default {
                None => None,
                Some(Expr::QuotedString(t) | Expr::Ident(t)) => Some(t.as_plain()?.to_owned()),
                _ => return None,
            });
        }

        // Optionally fuse a positional helper call and the surrounding CSS
        // var() call. The local temporary must be used only by interpolation.
        let mut wrapper = None;
        let target;
        let callee = match &*owner.def.body {
            [Stmt::Return(_)] => owner,
            [Stmt::VarDecl(v), Stmt::Return(Expr::Func(css))] => {
                let Expr::Func(call) = &v.value else {
                    return None;
                };
                let [a] = &*css.args else { return None };
                let env = &owner.env_modules;
                if v.namespace.is_some()
                    || v.is_global
                    || v.is_default
                    || css.module.is_some()
                    || css.name != "var"
                    || a.name.is_some()
                    || a.splat
                    || !interpolates(&a.value, &v.name)
                    || !env.star_user_modules.is_empty()
                    || !env.star_modules.is_empty()
                    || call.module.is_some()
                    || call.name.starts_with("--")
                    || call.name == "if"
                    || call.args.len() != slots.len()
                {
                    return None;
                }
                for (arg, param) in call.args.iter().zip(&slots) {
                    if arg.splat
                        || arg.name.is_some()
                        || !matches!(&arg.value, Expr::Var { name, .. } if name.as_ref() == *param)
                    {
                        return None;
                    }
                }
                let name = normalize_arg_name(&call.name).into_owned();
                target = lookup(owner, &name)?;
                if target.def.params.rest.is_some() || target.def.params.params.len() != slots.len()
                {
                    return None;
                }
                wrapper = Some(Wrapper {
                    name,
                    target: Rc::downgrade(&target),
                });
                &target
            }
            _ => return None,
        };

        let [Stmt::Return(e)] = &*callee.def.body else {
            return None;
        };
        let (template, quoted) = match e {
            Expr::QuotedString(t) => (t, true),
            Expr::Ident(t) => (t, false),
            _ => return None,
        };
        let Template::Parts(parts) = template else {
            return None;
        };
        let mut pieces = Vec::with_capacity(parts.len());
        let mut capacity = 0;
        for p in &**parts {
            pieces.push(match p {
                TplPiece::Lit(s) => {
                    capacity += s.len();
                    Piece::Text(s.clone())
                }
                TplPiece::Interp(expr) => {
                    capacity += 10;
                    match expr.as_ref() {
                        Expr::Var { name, .. } => {
                            let i = callee
                                .def
                                .params
                                .params
                                .iter()
                                .position(|p| p.name == *name)?;
                            Piece::Argument(i)
                        }
                        Expr::NsVar(n) if !is_private_member(&n.name) => {
                            let module = callee.env_modules.used_user_modules.get(&n.module)?;
                            Piece::Member(Rc::downgrade(module), n.name.clone())
                        }
                        _ => return None,
                    }
                }
            });
        }
        Some(Box::new(Self {
            pieces,
            defaults,
            quoted,
            wrapper,
            capacity,
        }))
    }
}

pub(super) fn render(owner: &UserCallable, args: &[Value]) -> Option<Value> {
    let plan = owner
        .template
        .get_or_init(|| Plan::compile(owner))
        .as_ref()?;
    if args.len() > plan.defaults.len() || plan.defaults[args.len()..].iter().any(Option::is_none) {
        return None;
    }
    if let Some(w) = &plan.wrapper {
        // Lexical function frames are live. On replacement, use the normal
        // interpreter even when the new function has the same arity.
        if lookup(owner, "var").is_some()
            || !Rc::ptr_eq(&lookup(owner, &w.name)?, &w.target.upgrade()?)
        {
            return None;
        }
    }
    let mut out = String::with_capacity(plan.capacity + 5);
    if plan.wrapper.is_some() {
        out.push_str("var(");
    }
    for piece in &plan.pieces {
        match piece {
            Piece::Text(t) => out.push_str(t),
            Piece::Argument(i) => match args.get(*i) {
                Some(Value::Slash(..)) => return None,
                Some(v) => interp_checked_into(&mut out, v).ok()?,
                None => out.push_str(plan.defaults[*i].as_ref()?),
            },
            Piece::Member(module, name) => {
                let v = module.upgrade()?.var(name)?.without_slash();
                interp_checked_into(&mut out, &v).ok()?;
            }
        }
    }
    if plan.wrapper.is_some() {
        // CSS function arguments serialize unquoted. Defer newlines and
        // private-use characters to the original CSS serializer.
        if !out.is_ascii() || out.contains('\n') {
            return None;
        }
        out.push(')');
    }
    #[cfg(call_counts)]
    crate::probe(
        if plan.wrapper.is_some() {
            "fused"
        } else {
            "template"
        },
        &owner.def.name,
        args.len(),
    );
    Some(Value::Str(SassStr {
        text: out.into(),
        quoted: plan.wrapper.is_none() && plan.quoted,
    }))
}
