// Mark the interpreter's dynamic loop extent, including calls from loop
// bodies. Restore enclosing state on early return, errors and unwinding.
thread_local! {
    static ACTIVE: std::cell::Cell<bool> = const { std::cell::Cell::new(false) };
}

pub(super) struct Loop(bool);

impl Loop {
    pub(super) fn enter() -> Self {
        Self(ACTIVE.replace(true))
    }

    pub(super) fn active() -> bool {
        ACTIVE.get()
    }
}

impl Drop for Loop {
    fn drop(&mut self) {
        ACTIVE.set(self.0);
    }
}
