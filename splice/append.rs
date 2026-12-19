// append() may return None after a partial write. Only use it with an
// uncommitted result or a scratch buffer that is cleared on the next use.
#[cfg(splice_append)]
pub(super) fn render_buffered(
    owner: &UserCallable,
    args: &[Value],
    out: &mut String,
) -> Option<Value> {
    out.clear();
    let quoted = append(owner, args, out)?;
    #[cfg(splice_counts)]
    crate::probe("helper", "buffer", out.len());
    Some(Value::Str(SassStr {
        text: Rc::from(out.as_str()),
        quoted,
    }))
}

#[cfg(splice_append)]
pub(super) fn render(owner: &UserCallable, args: &[Value]) -> Option<Value> {
    let mut out = String::new();
    let quoted = append(owner, args, &mut out)?;
    Some(Value::Str(SassStr {
        text: out.into(),
        quoted,
    }))
}
