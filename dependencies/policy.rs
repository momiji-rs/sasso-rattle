// Included by the experiment 30 memoizer. Capture only exact scalar values
// in the lexical global frame. Each argument key has its own read set.
const WATCH: u8 = 1;
const BACKOFF: u8 = 2;
const MAX_READS: usize = 4;
const FAILURES: u8 = 4;
const PAUSE: u8 = 32;
thread_local! {
    static POLICY: Cell<u8> = const { Cell::new(0) };
}

pub(crate) fn policy(mode: &str) {
    POLICY.set(match mode.trim_end_matches("-c") {
        "base" => 0,
        "watch" => WATCH,
        "backoff" => BACKOFF,
        "both" => WATCH | BACKOFF,
        _ => panic!("unknown dependency policy"),
    });
}

#[derive(PartialEq, Eq)]
enum Scalar {
    Null,
    Bool(bool),
    Number(u64),
    Text(bool, Rc<str>),
}

impl Scalar {
    fn read(v: &Value) -> Option<Self> {
        match v {
            Value::Null => Some(Self::Null),
            Value::Bool(b) => Some(Self::Bool(*b)),
            Value::Number(n) if n.is_unitless() => Some(Self::Number(n.value.to_bits())),
            Value::Str(s) if s.text.len() <= 64 => Some(Self::Text(s.quoted, s.text.clone())),
            _ => None,
        }
    }
}

#[derive(Default)]
pub(super) struct Reads(RefCell<Vec<(Box<str>, Scalar)>>);

impl Reads {
    fn record(&self, global: &Scope, name: &str) -> bool {
        if POLICY.get() & WATCH == 0 || name.len() > 64 {
            return false;
        }
        let mut deps = self.0.borrow_mut();
        // A store to this frame would disqualify the whole invocation.
        if deps.iter().any(|(key, _)| &**key == name) {
            return true;
        }
        if deps.len() == MAX_READS {
            return false;
        }
        let Some(v) = global.borrow().get(name).and_then(Scalar::read) else {
            return false;
        };
        deps.push((name.into(), v));
        true
    }

    fn valid(&self, f: &UserCallable) -> bool {
        let deps = self.0.borrow();
        if deps.is_empty() {
            return true;
        }
        let global = f.env[0].borrow();
        deps.iter()
            .all(|(k, v)| global.get(k).and_then(Scalar::read).as_ref() == Some(v))
    }
}

pub(super) type Slot = OnceCell<Box<State>>;

#[derive(Default)]
pub(super) struct State {
    entries: RefCell<HashMap<Key, (Number, Reads)>>,
    failures: Cell<u8>,
    remaining: Cell<u8>,
}

impl State {
    // Only admissions pause. Already stored keys must still validate before
    // hitting, including while another key is repeatedly invalidated.
    fn failed(&self, f: &UserCallable) {
        if POLICY.get() & BACKOFF == 0 || self.remaining.get() != 0 {
            return;
        }
        let n = self.failures.get() + 1;
        if n == FAILURES {
            self.remaining.set(PAUSE);
            self.failures.set(0);
            count("pause", f);
        } else {
            self.failures.set(n);
        }
    }

    fn query(&self, f: &UserCallable, key: &Key, limit: usize) -> Option<Lookup> {
        let mut entries = self.entries.borrow_mut();
        if let Some((n, reads)) = entries.get(key) {
            if reads.valid(f) {
                self.failures.set(0);
                count("hit", f);
                return Some(Lookup::Hit(n.clone()));
            }
            // Evict before applying the limit or backoff. A changed value
            // must never leave a stale entry usable by the next lookup.
            entries.remove(key);
            count("stale", f);
            self.failed(f);
        }
        if self.remaining.get() != 0 {
            self.remaining.set(self.remaining.get() - 1);
            count("bypass", f);
            return Some(Lookup::Skip);
        }
        if entries.len() >= limit {
            count("full", f);
            return Some(Lookup::Skip);
        }
        None
    }
}

impl Lookup {
    pub(super) fn finish(self, f: &UserCallable, clean: bool, value: &Value, reads: &Reads) {
        let Self::Miss(key) = self else { return };
        if clean {
            if let Value::Number(n) = value {
                if n.is_unitless() {
                    let deps = reads.0.take();
                    if !deps.is_empty() {
                        count("guarded", f);
                    }
                    let state = f.path_cache.get_or_init(Default::default);
                    state
                        .entries
                        .borrow_mut()
                        .insert(key, (n.clone(), Reads(RefCell::new(deps))));
                    count("stored", f);
                    return;
                }
            }
        }
        count(if clean { "other" } else { "rejected" }, f);
        if POLICY.get() & BACKOFF != 0 {
            f.path_cache.get_or_init(Default::default).failed(f);
        }
    }
}
