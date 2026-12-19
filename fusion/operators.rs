// Only combine operands whose evaluation cannot call Sass or host code.
// Every failed match can be retried in the normal evaluator in source order.
use super::*;
use crate::ast::FuncCall;
use std::cell::Cell;

const LEAF: u8 = 1;
const TYPE: u8 = 2;
const PREDICATE: u8 = 4;
const CHANNEL: u8 = 8;
const PAIR: u8 = 16;
const PRODUCT: u8 = 32;
thread_local! {
    static ENABLED: Cell<u8> = const {Cell::new(0)};
    static AUDIT: Cell<bool> = const {Cell::new(false)};
}
pub(crate) fn configure(mode: &str) {
    super::early::configure("forward");
    AUDIT.set(mode.starts_with("audit-"));
    ENABLED.set(
        match mode.trim_start_matches("audit-").trim_end_matches("-c") {
            "base" => 0,
            "leaf" => LEAF,
            "type" => TYPE,
            "predicate" => PREDICATE,
            "channel" => CHANNEL,
            "pair" => PAIR,
            "product" => PRODUCT,
            "tests" => LEAF | TYPE | PREDICATE,
            "all" => LEAF | TYPE | PREDICATE | CHANNEL | PAIR | PRODUCT,
            _ => panic!("unknown fusion mode"),
        },
    );
}

fn note(event: &str) {
    if AUDIT.get() {
        crate::probe("fused", event, 0)
    }
}
fn text(e: &Expr) -> Option<&str> {
    match e {
        Expr::Ident(Template::Lit(t)) | Expr::QuotedString(Template::Lit(t)) => Some(t),
        _ => None,
    }
}
fn positional(call: &FuncCall) -> bool {
    call.args.iter().all(|a| !a.splat && a.name.is_none())
}
fn unparen(e: &Expr) -> &Expr {
    if let Expr::Paren(x) = e {
        x
    } else {
        e
    }
}

impl Evaluator<'_> {
    fn global_available(&self, call: &FuncCall) -> bool {
        call.module.is_none()
            && self.absent_function(&call.name)
            && self.star_user_modules.is_empty()
            && self.star_modules.is_empty()
            && self.options.functions.is_empty()
    }

    fn module_is(&self, call: &FuncCall, owner: &str) -> Option<()> {
        match self.resolve_site(call, call.module.as_deref()?) {
            Some(early::Resolved::Builtin(m)) if m == owner => Some(()),
            _ => None,
        }
    }

    fn direct_eq(&self, e: &Expr, rhs: &Expr) -> Option<bool> {
        let Expr::Var { name, hint, .. } = e else {
            return None;
        };
        self.read_site(name, hint, |v| match rhs {
            Expr::Null => Some(matches!(v, Value::Null)),
            Expr::Bool(b) => Some(matches!(v,Value::Bool(x) if x==b)),
            Expr::Number(n, u) => Some(v.sass_eq(&Value::Number(Number::with_shared_unit(*n, u)))),
            other => {
                let s = text(other)?;
                Some(matches!(v,Value::Str(x) if x.text.as_ref()==s))
            }
        })?
    }

    fn type_eq(&mut self, f: &FuncCall, rhs: &Expr) -> Option<bool> {
        let expected = text(rhs)?;
        let [arg] = f.args.as_ref() else { return None };
        let Expr::Var { name, hint, .. } = &arg.value else {
            return None;
        };
        if !positional(f) {
            return None;
        }
        if f.module.is_some() {
            self.module_is(f, "meta")?;
        } else if !self.global_available(f) {
            return None;
        }
        let actual = self.read_site(name, hint, Value::type_name)?;
        if f.module.is_none() {
            self.emit_call_deprecations(&f.name, None, f.pos, f.length);
        }
        Some(actual == expected)
    }

    fn map_op(&self, f: &FuncCall) -> Option<Value> {
        self.module_is(f, "map")?;
        self.residual(f, &f.name, Some("map"))
    }

    // Only the unitless part runs natively. Number multiplication and
    // addition remain two separate operations, in the original order.
    fn product_get(&self, lhs: &Expr, rhs: &Expr) -> Option<Value> {
        let Expr::Binary {
            op: BinOp::Mul,
            lhs: a,
            rhs: b,
            ..
        } = unparen(lhs)
        else {
            return None;
        };
        let Expr::Func(get) = rhs else { return None };
        if get.name != "get" {
            return None;
        }
        let product = self.unitless_leaf(a)? * self.unitless_leaf(b)?;
        let Value::Number(n) = self.map_op(get)? else {
            return None;
        };
        if !n.is_unitless() {
            return None;
        }
        note("product");
        Some(Value::Number(Number::unitless(product + n.value)))
    }

    #[inline]
    pub(super) fn fuse_binary(&mut self, op: BinOp, lhs: &Expr, rhs: &Expr) -> Option<Value> {
        let flags = ENABLED.get();
        if flags == 0
            || self.options.source_map
            || self.in_plain_css
            || self.in_supports_declaration
        {
            return None;
        }
        match op {
            BinOp::Eq | BinOp::Neq => {
                let equal = match lhs {
                    Expr::Var { .. } if flags & LEAF != 0 => {
                        let equal = self.direct_eq(lhs, rhs)?;
                        note("leaf");
                        equal
                    }
                    Expr::Func(f) if flags & TYPE != 0 && f.name == "type-of" => {
                        let equal = self.type_eq(f, rhs)?;
                        note("type");
                        equal
                    }
                    Expr::Func(f) if flags & PREDICATE != 0 && f.name == "has-key" => {
                        let Expr::Bool(expected) = rhs else {
                            return None;
                        };
                        let Value::Bool(found) = self.map_op(f)? else {
                            return None;
                        };
                        note("predicate");
                        found == *expected
                    }
                    _ => return None,
                };
                Some(Value::Bool(equal ^ matches!(op, BinOp::Neq)))
            }
            BinOp::Gt | BinOp::Lt | BinOp::Ge | BinOp::Le if flags & CHANNEL != 0 => {
                let (Expr::Func(a), Expr::Func(b)) = (lhs, rhs) else {
                    return None;
                };
                if a.name != "channel" || b.name != "channel" {
                    return None;
                }
                self.module_is(a, "color")?;
                self.module_is(b, "color")?;
                let (space, index, x) = self.channel_operand(a)?;
                let (other, i, y) = self.channel_operand(b)?;
                if space != other || index != i {
                    return None;
                }
                note("channel");
                Some(Value::Bool(match op {
                    BinOp::Gt => x > y,
                    BinOp::Lt => x < y,
                    BinOp::Ge => x >= y,
                    _ => x <= y,
                }))
            }
            BinOp::Add if flags & PRODUCT != 0 => self.product_get(lhs, rhs),
            _ => None,
        }
    }

    // Some(None) is an absent key. Some(Some(Null)) selects the true arm.
    pub(super) fn paired_if(&mut self, condition: &Expr, yes: &Expr) -> Option<Option<Value>> {
        if ENABLED.get() & PAIR == 0
            || self.options.source_map
            || self.in_plain_css
            || self.in_supports_declaration
        {
            return None;
        }
        let (Expr::Func(has), Expr::Func(get)) = (condition, yes) else {
            return None;
        };
        if has.name != "map-has-key"
            || get.name != "map-get"
            || !self.global_available(has)
            || !self.global_available(get)
            || !positional(has)
            || !positional(get)
        {
            return None;
        }
        let ([a, k], [b, j]) = (has.args.as_ref(), get.args.as_ref()) else {
            return None;
        };
        let (Expr::Var { name, hint, .. }, Expr::Var { name: other, .. }) = (&a.value, &b.value)
        else {
            return None;
        };
        if name != other || text(&k.value)? != text(&j.value)? {
            return None;
        }
        let map = self.read_site(name, hint, |v| match v {
            Value::Map(m) => Some(m.clone()),
            _ => None,
        })??;
        let selected = self.pair_lookup(has, &map)?;
        self.emit_call_deprecations(&has.name, None, has.pos, has.length);
        if selected.is_some() {
            self.emit_call_deprecations(&get.name, None, get.pos, get.length);
        }
        note("pair");
        Some(selected)
    }
}
