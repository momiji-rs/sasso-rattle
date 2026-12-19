impl Value {
    // A lexical read returns the top-level quotient. Cloning an entire Slash
    // first would also copy the spelling and allocate a new box to discard.
    #[inline]
    pub(crate) fn read_binding(&self) -> Self {
        match self {
            Self::Slash(n, _) => Self::Number((**n).clone()),
            _ => self.clone(),
        }
    }

    // Keep the ordinary move at the call site. Freeing the spelling and the
    // boxed quotient needs allocator logic only on the rare slash path.
    #[cfg(read_cold)]
    #[cold]
    #[inline(never)]
    fn take_slash(self) -> Self {
        match self {
            Self::Slash(n, _) => Self::Number(*n),
            other => other,
        }
    }
}
