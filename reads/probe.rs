// Only the untimed observer installs these counters.
use crate::ast::{Expr, Template};
use crate::value::Value;
use std::cell::Cell;

thread_local! {
    static SITE: Cell<&'static str> = const {Cell::new("other")};
}

pub(crate) fn kind(v: &Value) -> &'static str {
    match v {
        Value::Slash(..) => "slash",
        Value::Number(n) if n.is_unitless() => "unitless",
        _ => v.type_name(),
    }
}

pub(crate) fn cloned(v: &Value) {
    crate::probe("clone", kind(v), 0);
    crate::probe(SITE.get(), kind(v), 0);
}

pub(crate) fn inspect<T>(site: &'static str, v: &Value, f: impl FnOnce(&Value) -> T) -> T {
    crate::probe("read", site, 0);
    crate::probe("read_type", kind(v), 0);
    let saved = SITE.replace(site);
    let result = f(v);
    SITE.set(saved);
    result
}

pub(crate) fn shape(e: &Expr) -> &'static str {
    match e {
        Expr::Var { .. } => "var",
        Expr::Func(_) => "call",
        Expr::NsVar(_) => "module",
        Expr::Number(..) => "number",
        Expr::QuotedString(Template::Lit(_)) | Expr::Ident(Template::Lit(_)) => "text",
        Expr::QuotedString(_) | Expr::Ident(_) => "template",
        Expr::Bool(_) => "bool",
        Expr::Null => "null",
        Expr::Color(_) => "color",
        Expr::Parent => "parent",
        Expr::Binary { .. } => "binary",
        Expr::Div { .. } => "division",
        Expr::Calc { .. } => "calc",
        Expr::Unary { .. } => "unary",
        Expr::InterpFunc(_) => "interpolated_call",
        Expr::List { .. } => "list",
        Expr::Paren(_) => "paren",
        Expr::Map(..) => "map",
        Expr::Interp(_) => "interpolation",
        Expr::ModernIf(_) => "modern_if",
    }
}
