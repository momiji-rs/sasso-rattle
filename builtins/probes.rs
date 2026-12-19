// Counter strings outlive the per-compile arena. Allocate them on System.
thread_local! {
    static FREQUENCY: std::cell::RefCell<std::collections::BTreeMap<String, usize>> =
        std::cell::RefCell::default();
}
fn probe(family: &str, name: &str, n: usize) {
    let _paused = crate::arena::pause();
    FREQUENCY.with(|freq| {
        *freq
            .borrow_mut()
            .entry(format!("{family}.{name}/{n}"))
            .or_default() += 1
    });
}
fn report() {
    FREQUENCY.with(|freq| {
        for (name, n) in freq.borrow().iter() {
            eprintln!("probe {n} {name}");
        }
    });
}
