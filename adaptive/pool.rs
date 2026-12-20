// Materialize owned keys only for the four samples or the promoted table.
// Pending misses hold cheap references while the evaluator runs the body.
use crate::value::Color;

const WINDOW: usize = 4;
const LIMIT: usize = 256;
type Inputs = (Rc<Color>, Option<Rc<Color>>);

#[derive(Default)]
struct Pool {
    recent: Vec<(Key, Value)>,
    oldest: usize,
    reused: bool,
    #[cfg(long_history)]
    evicted: Vec<u64>,
    #[cfg(long_history)]
    cursor: usize,
    table: HashMap<Key, Value>,
}

#[cfg(long_history)]
fn fingerprint(key: &Key) -> u64 {
    use std::hash::{Hash, Hasher};
    let mut h = crate::fxhash::FxHasher::default();
    key.hash(&mut h);
    h.finish()
}

impl Pool {
    fn lookup(&mut self, key: &Key, f: &UserCallable) -> Option<Value> {
        if !self.table.is_empty() {
            let value = self.table.get(key)?;
            count("table", f);
            return Some(value.clone());
        }
        let (_, value) = self.recent.iter().find(|(k, _)| k == key)?;
        self.reused = true;
        count("window", f);
        Some(value.clone())
    }

    fn store(&mut self, key: Key, v: Value, f: &UserCallable) {
        if !self.table.is_empty() {
            self.table.insert(key, v);
            return;
        }
        if self.recent.len() < WINDOW {
            if self.recent.is_empty() {
                self.recent.reserve_exact(WINDOW);
            }
            self.recent.push((key, v));
            return;
        }
        // Fingerprints influence allocation only. Even a collision forces
        // normal evaluation and an exact key comparison on every lookup.
        #[cfg(long_history)]
        if !self.reused && !self.evicted.is_empty() && self.evicted.contains(&fingerprint(&key)) {
            self.reused = true;
            count("distant", f);
        }
        if self.reused {
            count("grow", f);
            self.table.reserve(WINDOW + 1);
            self.table.extend(self.recent.drain(..));
            self.table.insert(key, v);
            return;
        }
        #[cfg(long_history)]
        {
            const HISTORY: usize = 64;
            let dropped = fingerprint(&self.recent[self.oldest].0);
            if self.evicted.len() < HISTORY {
                if self.evicted.is_empty() {
                    self.evicted.reserve_exact(HISTORY);
                }
                self.evicted.push(dropped);
            } else {
                self.evicted[self.cursor] = dropped;
                self.cursor = (self.cursor + 1) % HISTORY;
            }
        }
        count("evict", f);
        self.recent[self.oldest] = (key, v);
        self.oldest = (self.oldest + 1) % WINDOW;
    }
}

impl Lookup {
    pub(super) fn finish(self, f: &UserCallable, v: &Value) {
        let Self::Miss((first, second)) = self else {
            return;
        };
        match v {
            Value::Number(_) => {}
            #[cfg(more_values)]
            Value::Str(_) | Value::Color(_) => {}
            _ => return,
        }
        let key = (
            memo::Key::from(first.as_ref()),
            second.as_deref().map(memo::Key::from),
        );
        let mut state = f.chroma.get().unwrap().borrow_mut();
        let cache = state.as_mut().unwrap();
        cache.values.store(key, v.clone(), f);
        count("stored", f);
    }
}
