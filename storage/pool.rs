// Direct-mapped dynamic unit handles. Every hit compares the complete
// spelling. Collisions replace one slot and never alias different units.
type Handles = [Option<Rc<Rc<str>>>; 16];
thread_local! {
    static HANDLES: std::cell::RefCell<Option<Handles>> = const { std::cell::RefCell::new(None) };
}

pub(crate) struct UnitScope(Option<Handles>);

impl UnitScope {
    pub(crate) fn enter() -> Self {
        Self(HANDLES.replace(Some(Default::default())))
    }
}

impl Drop for UnitScope {
    fn drop(&mut self) {
        HANDLES.set(self.0.take());
    }
}

fn dynamic_unit(unit: &str) -> Rc<Rc<str>> {
    HANDLES.with_borrow_mut(|active| {
        let Some(slots) = active else {
            return Rc::new(Rc::from(unit));
        };
        let i = (unit.as_bytes().first().copied().unwrap_or_default() as usize ^ unit.len())
            % slots.len();
        if let Some(old) = &slots[i] {
            if &***old == unit {
                return Rc::clone(old);
            }
        }
        // Never retain an arena pointer in thread-local storage, even
        // across nested compilation, unwinding or paused allocations.
        let _pause = crate::arena::pause();
        let handle = Rc::new(Rc::<str>::from(unit));
        slots[i] = Some(Rc::clone(&handle));
        handle
    })
}

#[cfg(test)]
mod pool_tests {
    use super::*;

    #[test]
    fn scoped_and_exact() {
        let first = {
            let _outer = UnitScope::enter();
            let a = dynamic_unit("px");
            assert!(Rc::ptr_eq(&a, &dynamic_unit("px")));
            {
                let _inner = UnitScope::enter();
                assert!(!Rc::ptr_eq(&a, &dynamic_unit("px")));
            }
            assert!(Rc::ptr_eq(&a, &dynamic_unit("px")));
            assert_eq!(&**dynamic_unit("pt"), "pt");
            assert_eq!(&**dynamic_unit("PX"), "PX");
            assert_eq!(&**a, "px");
            a
        };
        let _other = UnitScope::enter();
        assert!(!Rc::ptr_eq(&first, &dynamic_unit("px")));
    }
}
