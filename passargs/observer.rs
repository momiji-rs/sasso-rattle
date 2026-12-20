// Exclusive subregions within the existing mixin and function phases.
// The guards also cover early returns and recursive calls.
use std::cell::{Cell, RefCell};
thread_local! {
    static NAME: RefCell<String> = RefCell::default();
    static REGION: Cell<&'static str> = const { Cell::new("dispatch") };
}

pub(crate) struct Call {
    previous: String,
    _region: Region,
}
pub(crate) struct Region(&'static str);

impl Call {
    pub(crate) fn enter(phase: &str, name: &str) -> Self {
        let label = format!("{phase}:{name}");
        crate::probe("calls", &label, 0);
        Self {
            previous: NAME.replace(label),
            _region: Region::enter("dispatch"),
        }
    }
}

impl Drop for Call {
    fn drop(&mut self) {
        NAME.replace(std::mem::take(&mut self.previous));
    }
}

impl Region {
    pub(crate) fn enter(label: &'static str) -> Self {
        Self(REGION.replace(label))
    }
}

impl Drop for Region {
    fn drop(&mut self) {
        REGION.set(self.0);
    }
}

pub(crate) fn frame() {
    NAME.with_borrow(|name| crate::probe("frames", name, 0));
}

pub(crate) fn cloned(v: &crate::value::Value) {
    let group = crate::OWNER.get();
    let ty = crate::reads_probe::kind(v);
    crate::probe("phase", ty, group);
    if group == crate::FUNCTIONS || group == crate::MIXINS {
        NAME.with_borrow(|name| {
            assert!(!name.is_empty());
            crate::probe(ty, &format!("{}@{}", name, REGION.get()), group);
        });
    }
}
