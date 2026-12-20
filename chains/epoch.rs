// A location can survive a nested call only while its bucket is untouched.
// The callee always starts with a fresh generation. Binding a name or
// introducing a shadow replaces that bucket, even for shared captured frames.
#[cfg(resume_slots)]
thread_local! {
    static ISSUED: Cell<u32> = const { Cell::new(1) };
}

#[cfg(resume_slots)]
const LIMIT: u32 = if cfg!(short_epoch) { 16 } else { u32::MAX };

#[cfg(resume_slots)]
pub(super) fn suspend() -> u32 {
    let previous = GENERATION.get();
    switch_chain();
    previous
}

#[cfg(resume_slots)]
pub(super) fn resume(previous: u32) {
    if ISSUED.get() == LIMIT {
        // Never reactivate an old stamp after exhausting the unique range.
        // All later transitions use the original increment and clear logic.
        switch_chain();
    } else {
        GENERATION.set(previous);
    }
}
