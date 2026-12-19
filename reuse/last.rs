// State lives in the existing recipe on the AST call site. Its module
// binding and the current lexical operands are checked before every lookup.
use super::*;
use crate::value::Color;
use std::cell::Cell;
use std::rc::Weak;

const SMALL: u8 = 1;
const DYNAMIC: u8 = 2;
const CHANNEL: u8 = 4;
const RECENT: u8 = 8;
thread_local! {
    static MODE: Cell<u8> = const {Cell::new(0)};
    static AUDIT: Cell<bool> = const {Cell::new(false)};
}

pub(crate) fn configure(mode: &str) {
    super::slots::configure("expand");
    AUDIT.set(mode.starts_with("audit-"));
    MODE.set(
        match mode.trim_start_matches("audit-").trim_end_matches("-c") {
            "base" => 0,
            "small" => SMALL,
            "dynamic" => DYNAMIC,
            "recent" => DYNAMIC | RECENT,
            "channel" => CHANNEL,
            "all" => SMALL | DYNAMIC | CHANNEL,
            _ => panic!("unknown reuse mode"),
        },
    );
}

pub(super) fn small() -> bool {
    MODE.get() & SMALL != 0
}
pub(super) fn dynamic() -> bool {
    MODE.get() & DYNAMIC != 0
}
pub(super) fn channel() -> bool {
    MODE.get() & CHANNEL != 0
}
pub(super) fn note(event: &str, name: &str) {
    if AUDIT.get() {
        crate::probe(event, name, 0);
    }
}

type Entries = Weak<Vec<(Value, Value)>>;
pub(super) enum Lookup {
    Fixed(Map, Value),
    // Keep the position, including a negative answer. A weak reference
    // prevents address reuse without retaining maps or forcing deep copies.
    Key(Entries, Rc<str>, Option<usize>),
    Recent(Entries, Vec<(Rc<str>, Option<usize>)>),
}

impl Evaluator<'_> {
    pub(super) fn recent_key(
        &self,
        map: &Map,
        key: &Value,
        text: &Rc<str>,
        last: &RefCell<Option<Lookup>>,
        has: bool,
        name: &str,
    ) -> Value {
        let current = Rc::downgrade(&map.entries);
        let mut slot = last.borrow_mut();
        let index = if MODE.get() & RECENT != 0 {
            if !matches!(*slot, Some(Lookup::Recent(..))) {
                *slot = Some(Lookup::Recent(current.clone(), Vec::with_capacity(8)));
            }
            let Some(Lookup::Recent(old, history)) = slot.as_mut() else {
                unreachable!()
            };
            if !old.ptr_eq(&current) {
                history.clear();
                *old = current;
            }
            if let Some(i) = history
                .iter()
                .position(|(saved, _)| Rc::ptr_eq(saved, text) || saved == text)
            {
                note("hit", name);
                history[..=i].rotate_right(1);
                history[0].1
            } else {
                note("miss", name);
                let pos = self.key_position(map, key);
                history.truncate(7);
                history.insert(0, (text.clone(), pos));
                pos
            }
        } else {
            match slot.as_ref() {
                Some(Lookup::Key(old, saved, position))
                    if old.ptr_eq(&current) && (Rc::ptr_eq(saved, text) || saved == text) =>
                {
                    note("hit", name);
                    *position
                }
                _ => {
                    note("miss", name);
                    let pos = self.key_position(map, key);
                    *slot = Some(Lookup::Key(current, text.clone(), pos));
                    pos
                }
            }
        };
        if has {
            Value::Bool(index.is_some())
        } else {
            index.map_or(Value::Null, |i| map.entries[i].1.clone().without_slash())
        }
    }
}

#[derive(Default)]
pub(super) struct LastChannel(RefCell<Option<(Weak<Color>, Number)>>);

impl LastChannel {
    pub(super) fn read(&self, color: &Rc<Color>, compute: impl FnOnce() -> Number) -> Number {
        let current = Rc::downgrade(color);
        let mut slot = self.0.borrow_mut();
        if let Some((old, value)) = slot.as_ref() {
            if old.ptr_eq(&current) {
                note("hit", "channel");
                return value.clone();
            }
        }
        note("miss", "channel");
        let value = compute();
        *slot = Some((current, value.clone()));
        value
    }
}
