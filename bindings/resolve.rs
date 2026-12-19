// AST sites keep locations only. Rebinding a slot never freezes its value.
// Separate fields in Expr::Var fit into the spare bytes next to the tag.
#[derive(Clone, Copy, PartialEq)]
enum Mode {
    Base,
    Small,
    Wide,
    Epoch,
    Bucket,
}

thread_local! {
    static MODE: Cell<Mode> = const { Cell::new(Mode::Base) };
    static AUDIT: Cell<bool> = const { Cell::new(false) };
    static CLOCK: Cell<u32> = const { Cell::new(1) };
    static CHAIN: Cell<u32> = const { Cell::new(1) };
    static CHANGED: [Cell<u32>; 64] = const { [const { Cell::new(0) }; 64] };
}

pub(crate) fn configure(mode: &str) {
    super::positions::configure("index");
    AUDIT.set(mode.starts_with("audit-"));
    MODE.set(
        match mode.trim_start_matches("audit-").trim_end_matches("-c") {
            "base" => Mode::Base,
            "small" => Mode::Small,
            "wide" => Mode::Wide,
            "epoch" => Mode::Epoch,
            "bucket" => Mode::Bucket,
            _ => panic!("unknown binding mode"),
        },
    );
    switch_chain();
}

fn note(event: &str, depth: usize) {
    if AUDIT.get() {
        crate::probe("resolve", event, depth);
    }
}

fn tick() -> u32 {
    // At saturation stop trusting stamps forever on this thread.
    let next = CLOCK.get().saturating_add(1);
    CLOCK.set(next);
    next
}

pub(super) fn switch_chain() {
    if matches!(MODE.get(), Mode::Epoch | Mode::Bucket) {
        CHAIN.set(tick());
    }
}

fn bucket(name: &str) -> usize {
    let first = name.as_bytes().first().copied().unwrap_or(0);
    (usize::from(first) ^ name.len().wrapping_mul(17)) & 63
}

fn introduced(name: &str) {
    match MODE.get() {
        Mode::Epoch => {
            tick();
        }
        Mode::Bucket => CHANGED.with(|a| a[bucket(name)].set(tick())),
        _ => {}
    }
}

fn stamp(name: &str) -> u32 {
    match MODE.get() {
        Mode::Epoch => CLOCK.get(),
        Mode::Bucket => CHAIN.get().max(CHANGED.with(|a| a[bucket(name)].get())),
        _ => 0,
    }
}

pub(super) fn local() -> Scope {
    if MODE.get() == Mode::Base {
        return new_scope();
    }
    Rc::new(RefCell::new(Frame::Local(Vec::new())))
}

pub(super) fn recycle(pool: &mut Vec<Scope>, mut scope: Scope) {
    if pool.len() >= SCOPE_POOL_MAX {
        return;
    }
    let Some(frame) = Rc::get_mut(&mut scope) else {
        return;
    };
    match frame.get_mut() {
        Frame::Local(v) => v.clear(),
        Frame::Table(t) if MODE.get() == Mode::Base && t.capacity() <= SCOPE_POOL_MAX_CAPACITY => {
            t.clear()
        }
        Frame::Table(_) => return,
    }
    pool.push(scope);
}

impl Evaluator<'_> {
    #[inline]
    pub(super) fn read_site<T>(
        &self,
        name: &str,
        hint: &Cell<u16>,
        version: &Cell<u32>,
        read: impl Fn(&Value) -> T,
    ) -> Option<T> {
        let current = stamp(name);
        let location = hint.get();
        let slot = usize::from(location as u8);
        if current != 0 && current != u32::MAX && current == version.get() {
            let index = usize::from(location >> 8);
            // A push starts empty, so it cannot hide the binding. A pop
            // either preserves its absolute index or puts it out of bounds.
            // Every new shadow and every environment swap changes the stamp.
            if let Some(scope) = self.scopes.get(index) {
                if let Frame::Local(items) = &*scope.borrow() {
                    if let Some((key, value)) = items.get(slot) {
                        if key == name {
                            note("direct", self.scopes.len() - index);
                            return Some(read(value));
                        }
                    }
                }
            }
        }
        for (index, scope) in self.scopes.iter().enumerate().rev() {
            let frame = scope.borrow();
            let depth = self.scopes.len() - index;
            match &*frame {
                Frame::Local(items) => {
                    let found = if items.get(slot).is_some_and(|p| p.0 == name) {
                        note("hint", depth);
                        slot
                    } else if let Some(i) = items.iter().position(|p| p.0 == name) {
                        note("search", depth);
                        i
                    } else {
                        continue;
                    };
                    if index <= 255 {
                        hint.set(((index as u16) << 8) | found as u16);
                        version.set(current);
                    }
                    return Some(read(&items[found].1));
                }
                Frame::Table(map) => {
                    if let Some(value) = map.get(name) {
                        note("table", depth);
                        return Some(read(value));
                    }
                }
            }
        }
        note("absent", self.scopes.len());
        None
    }
}
