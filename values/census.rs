// Used only in an untimed build. Counters reflect explicit Value::clone
// calls (including recursive clones), not ordinary Rust moves.
impl Clone for Value {
    fn clone(&self) -> Self {
        crate::probe("clone", self.type_name(), 0);
        match self {
            Self::Number(n) => Self::Number(n.clone()),
            Self::Color(c) => Self::Color(c.clone()),
            Self::Str(s) => Self::Str(s.clone()),
            Self::List(l) => Self::List(l.clone()),
            Self::Map(m) => Self::Map(m.clone()),
            Self::Bool(b) => Self::Bool(*b),
            Self::Null => Self::Null,
            Self::Slash(n, s) => Self::Slash(n.clone(), s.clone()),
            Self::Calc(c) => Self::Calc(c.clone()),
            Self::Function(f) => Self::Function(f.clone()),
            Self::Mixin(m) => Self::Mixin(m.clone()),
            Self::Module(m) => Self::Module(m.clone()),
        }
    }
}
