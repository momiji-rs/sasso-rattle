// The cache covers a single map in one evaluator. A weak handle prevents
// address reuse and detaches on Rc::make_mut without keeping all values alive.
use super::*;
use crate::fxhash::FxHashMap;
use std::cell::Cell;
use std::rc::Weak;

thread_local! {
    static ENABLED: Cell<bool> = const { Cell::new(false) };
    static AUDIT: Cell<bool> = const { Cell::new(false) };
}

pub(crate) fn configure(mode: &str) {
    super::intrinsic::configure("all");
    AUDIT.set(mode.starts_with("audit-"));
    ENABLED.set(
        match mode.trim_start_matches("audit-").trim_end_matches("-c") {
            "scan" => false,
            "index" => true,
            _ => panic!("unknown position mode"),
        },
    );
}

fn note(event: &str) {
    if AUDIT.get() {
        crate::probe("position", event, 0);
    }
}

#[derive(Default)]
pub(super) struct Cache {
    entries: Weak<Vec<(Value, Value)>>,
    visits: usize,
    ready: bool,
    strings: FxHashMap<Rc<str>, usize>,
}

impl Evaluator<'_> {
    pub(super) fn key_position(&self, map: &Map, key: &Value) -> Option<usize> {
        let scan = || map.entries.iter().position(|(k, _)| k.sass_eq(key));
        let len = map.entries.len();
        if !ENABLED.get()
            || len < 64
            || self.options.source_map
            || self.in_supports_declaration
            || self.in_plain_css
        {
            return scan();
        }
        let Value::Str(s) = key else { return scan() };
        let mut state = self.key_positions.borrow_mut();
        let cache = state.get_or_insert_with(Box::<Cache>::default);
        let current = Rc::downgrade(&map.entries);
        if !cache.entries.ptr_eq(&current) {
            note("switch");
            cache.entries = current;
            cache.strings.clear();
            cache.visits = 0;
            cache.ready = false;
        }
        if !cache.ready {
            // Count actual comparisons. Repeated reads near the start need
            // no allocation for an index until they repay three full scans.
            if cache.visits < len.saturating_mul(3) {
                note("scan");
                let found = scan();
                cache.visits = cache.visits.saturating_add(found.map_or(len, |i| i + 1));
                return found;
            }
            note("build");
            cache.strings.reserve(len);
            for (i, (k, _)) in map.entries.iter().enumerate() {
                if let Value::Str(t) = k {
                    cache.strings.entry(Rc::clone(&t.text)).or_insert(i);
                }
            }
            cache.ready = true;
        }
        note("indexed");
        cache.strings.get(&s.text).copied()
    }

    pub(super) fn indexed_get<'m>(&self, map: &'m Map, key: &Value) -> Option<&'m Value> {
        self.key_position(map, key).map(|i| &map.entries[i].1)
    }
}
