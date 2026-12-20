// Only in the observer. Exact positional colors are grouped per closure.
// A repeated key says nothing about the current value of captured bindings.
thread_local! {
    static VISITS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}

pub(super) fn visit() {
    VISITS.set(VISITS.get() + 1);
}

fn color_group(f: &UserCallable, args: &EvaledArgs) -> Option<&'static str> {
    if !args.1.is_empty() || args.0.is_empty() || args.0.len() != f.def.params.params.len() {
        return None;
    }
    let keys = args
        .0
        .iter()
        .map(|v| match v {
            Value::Color(c) => Some(super::memo::Key::from(c.as_ref())),
            _ => None,
        })
        .collect::<Option<Vec<_>>>()?;
    Some(if f.observed.borrow_mut().insert(keys, ()).is_some() {
        "repeat"
    } else {
        "first"
    })
}
