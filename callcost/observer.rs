// Only the untimed build records operation names. Nested calls restore their
// caller on return, including on early returns and errors.
use crate::value::Value;
use std::cell::RefCell;

thread_local! {
    static ACTIVE: RefCell<String> = RefCell::default();
}

pub(crate) struct Operation(String);

impl Operation {
    pub(crate) fn enter(module: &str, name: &str) -> Self {
        let key = format!("{module}:{name}");
        crate::probe("calls", &key, 0);
        Self(ACTIVE.replace(key))
    }
}

impl Drop for Operation {
    fn drop(&mut self) {
        ACTIVE.replace(std::mem::take(&mut self.0));
    }
}

pub(crate) fn cloned(v: &Value) {
    let ty = crate::reads_probe::kind(v);
    crate::probe("phase", ty, crate::OWNER.get());
    if crate::OWNER.get() == super::BUILTIN_GROUP {
        ACTIVE.with_borrow(|name| {
            assert!(!name.is_empty());
            crate::probe(ty, name, 0);
        });
    }
}
