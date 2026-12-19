// One direct-mapped location per name bucket, shared across AST sites.
// No Rc, string or arena pointers are kept outside the compiler.
#[derive(Clone, Copy, PartialEq, PartialOrd)]
enum Mode {
    Lazy,
    Bind,
    Write,
    Expand,
}
thread_local! {
    static MODE: Cell<Mode> = const { Cell::new(Mode::Lazy) };
    static AUDIT: Cell<bool> = const { Cell::new(false) };
    static GENERATION: Cell<u32> = const { Cell::new(1) };
    static SITES: [Cell<(u32,u16)>;256] = const { [const { Cell::new((0,0)) }; 256] };
}

pub(crate) fn configure(mode: &str) {
    super::positions::configure("index");
    AUDIT.set(mode.starts_with("audit-"));
    MODE.set(
        match mode.trim_start_matches("audit-").trim_end_matches("-c") {
            "lazy" => Mode::Lazy,
            "bind" => Mode::Bind,
            "write" => Mode::Write,
            "expand" => Mode::Expand,
            _ => panic!("unknown directory mode"),
        },
    );
    switch_chain();
}

fn note(event: &str, depth: usize) {
    if AUDIT.get() {
        crate::probe("directory", event, depth);
    }
}

pub(super) fn switch_chain() {
    let generation = GENERATION.get();
    if generation == u32::MAX {
        SITES.with(|all| {
            for site in all {
                site.set((0, 0))
            }
        });
        GENERATION.set(1);
    } else {
        GENERATION.set(generation + 1);
    }
}

fn bucket(name: &str) -> usize {
    let bytes = name.as_bytes();
    usize::from(
        bytes.first().copied().unwrap_or(0)
            ^ bytes.last().copied().unwrap_or(0).rotate_left(3)
            ^ (bytes.len() as u8).wrapping_mul(17),
    )
}

fn remember(key: usize, index: usize, slot: usize) {
    // Only a local slot may be published. An oversized chain, unknown
    // insertion point or table insertion must evict any outer hint.
    let pair = if index > 0 && index <= 255 {
        (GENERATION.get(), ((index as u16) << 8) | slot as u16)
    } else {
        (0, 0)
    };
    SITES.with(|all| all[key].set(pair));
}

fn introduced(name: &str, index: usize, slot: usize) {
    let publish = MODE.get() >= Mode::Bind && index != 0;
    remember(bucket(name), if publish { index } else { 0 }, slot);
}

fn location(key: usize) -> Option<(usize, usize)> {
    let (generation, pair) = SITES.with(|all| all[key].get());
    (generation == GENERATION.get()).then_some((usize::from(pair >> 8), usize::from(pair as u8)))
}

pub(super) fn local() -> Scope {
    Rc::new(RefCell::new(Frame::Local(Vec::new())))
}

pub(super) fn recycle(pool: &mut Vec<Scope>, mut scope: Scope) {
    if pool.len() < SCOPE_POOL_MAX {
        if let Some(frame) = Rc::get_mut(&mut scope) {
            if let Frame::Local(items) = frame.get_mut() {
                items.clear();
                pool.push(scope);
            }
        }
    }
}

impl Evaluator<'_> {
    // An empty push cannot hide a binding. Popping its frame makes the
    // location out of bounds. Any new shadow overwrites the same bucket.
    // A full environment switch discards every location in constant time.
    #[inline]
    pub(super) fn read_site<T>(
        &self,
        name: &str,
        hint: &Cell<u16>,
        read: impl Fn(&Value) -> T,
    ) -> Option<T> {
        let key = bucket(name);
        if let Some((index, i)) = location(key) {
            if let Some(scope) = self.scopes.get(index) {
                if let Frame::Local(items) = &*scope.borrow() {
                    if let Some((stored, value)) = items.get(i) {
                        if stored == name {
                            note("direct", self.scopes.len() - index);
                            return Some(read(value));
                        }
                    }
                }
            }
        }
        for (index, scope) in self.scopes.iter().enumerate().rev() {
            let frame = scope.borrow();
            match &*frame {
                Frame::Local(items) => {
                    let slot = usize::from(hint.get());
                    let found = if items.get(slot).is_some_and(|p| p.0 == name) {
                        slot
                    } else if let Some(i) = items.iter().position(|p| p.0 == name) {
                        i
                    } else {
                        continue;
                    };
                    note("walk", self.scopes.len() - index);
                    hint.set(found as u16);
                    remember(key, index, found);
                    return Some(read(&items[found].1));
                }
                Frame::Table(map) => {
                    if let Some(value) = map.get(name) {
                        note("table", self.scopes.len() - index);
                        return Some(read(value));
                    }
                }
            }
        }
        None
    }

    pub(super) fn write_site(&self, name: &str, val: Value) -> Result<(), Value> {
        if MODE.get() >= Mode::Write && !self.options.source_map {
            if let Some((index, slot)) = location(bucket(name)) {
                if let Some(scope) = self.scopes.get(index) {
                    if let Frame::Local(items) = &mut *scope.borrow_mut() {
                        if let Some((stored, out)) = items.get_mut(slot) {
                            if stored == name {
                                *out = val;
                                note("write", self.scopes.len() - index);
                                return Ok(());
                            }
                        }
                    }
                }
            }
        }
        Err(val)
    }
}

// A host callback can create another evaluator on the same thread. Its
// directory must expire before the caller resumes, including on errors.
pub(super) struct ResetOnExit;
impl Drop for ResetOnExit {
    fn drop(&mut self) {
        switch_chain();
    }
}
