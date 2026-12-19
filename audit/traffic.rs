// A fresh single-threaded driver process reports after the first compile.
// The allocator hooks must never allocate or hold a borrow across a call.
use std::cell::Cell;
thread_local! {
    static OWNER: Cell<usize> = const { Cell::new(0) };
    static REQUESTS: [[Cell<usize>;4]; GROUPS] = const {
        [const { [const { Cell::new(0) };4] }; GROUPS]
    };
    static CALLS: [Cell<usize>;METHODS] = const { [const { Cell::new(0) };METHODS] };
    static KINDS: [Cell<usize>;2] = const { [const { Cell::new(0) };2] };
}

struct Phase(usize);

impl Phase {
    fn enter(group: usize, method: usize) -> Self {
        CALLS.with(|a| a[method].set(a[method].get() + 1));
        Self(OWNER.replace(group))
    }
}

impl Drop for Phase {
    fn drop(&mut self) {
        OWNER.set(self.0);
    }
}

fn call_kind(which: usize) {
    KINDS.with(|a| a[which].set(a[which].get() + 1));
}

fn traffic(field: usize, amount: usize) {
    let group = OWNER.get();
    if group != 0 {
        REQUESTS.with(|a| {
            let count = &a[group][field];
            count.set(count.get() + amount);
        });
    }
}

fn report_traffic() {
    assert_eq!(OWNER.get(), 0);
    let data = REQUESTS.with(|a| a.each_ref().map(|row| row.each_ref().map(Cell::get)));
    let calls = CALLS.with(|a| a.each_ref().map(Cell::get));
    let kinds = KINDS.with(|a| a.each_ref().map(Cell::get));
    eprintln!("TRAFFIC [{data:?},{calls:?},{kinds:?}]");
}
