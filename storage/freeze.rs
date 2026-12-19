// A node belongs to one parsed sheet and is dropped inside its compile
// scope. Values here can only reference immutable, context-free literals.
#[derive(Default)]
pub(crate) struct LiteralCache {
    saved: std::cell::OnceCell<Box<crate::value::Value>>,
}

impl LiteralCache {
    pub(crate) fn read(&self) -> Option<crate::value::Value> {
        self.saved.get().map(|v| (**v).clone())
    }

    pub(crate) fn capture<'a>(
        &self,
        value: &crate::value::Value,
        len: usize,
        mut children: impl Iterator<Item = &'a Expr>,
    ) {
        if len < 4 {
            return;
        }
        let constant = children.all(|e| match e {
            Expr::Number(..) | Expr::Bool(_) | Expr::Null | Expr::Color(_) => true,
            Expr::Ident(t) | Expr::QuotedString(t) => t.as_plain().is_some(),
            _ => false,
        });
        if constant {
            let _ = self.saved.set(Box::new(value.clone()));
        }
    }
}
