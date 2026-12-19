// Independent, untimed observer. A scope starts before argument evaluation
// and switches to the body at lexical entry, including default binding.
use crate::ast::{Expr, Template};
use std::cell::RefCell;

thread_local! {
    static CURRENT: RefCell<Option<(String, bool)>> = const { RefCell::new(None) };
}

pub(crate) struct Frame(Option<(String, bool)>);

impl Frame {
    pub(crate) fn enter(kind: &str, name: &str) -> Self {
        let key = format!("{kind}:{name}");
        crate::probe("frame", &key, 0);
        Self(CURRENT.replace(Some((key, false))))
    }

    pub(crate) fn body(&self) {
        CURRENT.with_borrow_mut(|current| {
            let (label, body) = current.as_mut().unwrap();
            assert!(!*body);
            *body = true;
            crate::probe("body", label, 0);
        });
    }
}

impl Drop for Frame {
    fn drop(&mut self) {
        CURRENT.set(self.0.take());
    }
}

pub(crate) fn expr(e: &Expr) {
    let detail;
    let kind = match e {
        Expr::Var { name, .. } => {
            detail = format!("var:{name}");
            &detail
        }
        Expr::Func(f) => {
            detail = match &f.module {
                Some(ns) => format!("call:{ns}.{}", f.name),
                None => format!("call:{}", f.name),
            };
            &detail
        }
        Expr::NsVar(_) => "module_variable",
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
    };
    CURRENT.with_borrow(|current| {
        let (label, phase) = match current {
            Some((name, body)) => (name.as_str(), usize::from(*body)),
            None => ("outside", 2),
        };
        crate::probe(label, kind, phase);
    });
}
