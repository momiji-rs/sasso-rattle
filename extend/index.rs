// Compiled inside selector/mod.rs. Plan lifetime is one module scope in
// one compile. Only equality-checked keys influence output.
use std::cell::{Cell, OnceCell, RefCell};
use std::rc::Rc;

thread_local! {
    static MODES: Cell<u8> = const { Cell::new(0) };
    static OBSERVE: Cell<bool> = const { Cell::new(false) };
    static METRICS: Cell<[usize; 8]> = const { Cell::new([0;8]) };
}

pub(crate) fn configure(mode: &str) {
    OBSERVE.set(mode.starts_with("audit-"));
    MODES.set(
        match mode.trim_start_matches("audit-").trim_end_matches("-c") {
            "base" => 0,
            "queue" => 1,
            "prune" => 2,
            "index" => 3,
            "share" => 4,
            "both" => 7,
            "compact" => 6,
            _ => panic!("unknown mode"),
        },
    );
}

pub(crate) fn report() {
    if OBSERVE.get() {
        eprintln!("EXTEND {:?}", METRICS.get());
    }
}

fn enabled(flag: u8) -> bool {
    MODES.get() & flag != 0
}
fn count(index: usize, n: usize) {
    if OBSERVE.get() {
        let mut counts = METRICS.get();
        counts[index] += n;
        METRICS.set(counts);
    }
}

type BatchIndex = FxHashMap<Simple, Vec<usize>>;
type Running = Vec<(Complex, bool, bool, String)>;

fn reverse_index(batches: &[Vec<Extension>]) -> Option<BatchIndex> {
    if !enabled(1) || batches.is_empty() {
        return None;
    }
    let mut by_target = BatchIndex::default();
    for (i, batch) in batches.iter().enumerate() {
        for e in batch {
            if let Some(t) = &e.target {
                let ids = by_target.entry(t.clone()).or_default();
                if ids.last() != Some(&i) {
                    ids.push(i);
                }
            }
        }
    }
    Some(by_target)
}

// The existing registration fold visits a batch at most once. New selector
// products can only schedule later batches. A bitset deduplicates candidates
// and preserves order independent of the iterator order of the hash table.
fn enqueue(index: &BatchIndex, simples: &FxHashSet<Simple>, pending: &mut [u64], first: usize) {
    for s in simples {
        if let Some(ids) = index.get(s) {
            for &i in &ids[ids.partition_point(|&i| i < first)..] {
                pending[i / 64] |= 1u64 << (i % 64);
            }
        }
    }
}

fn scheduled(
    mut current: Running,
    mut simples: FxHashSet<Simple>,
    plan: &ExtendPlan,
    index: &BatchIndex,
    excluded: &FxHashSet<usize>,
    scope: &str,
) -> Running {
    let mut bits = vec![0u64; plan.batches.len().div_ceil(64)];
    enqueue(index, &simples, &mut bits, 0);
    count(0, plan.batches.len());
    for word in 0..bits.len() {
        while bits[word] != 0 {
            let i = word * 64 + bits[word].trailing_zeros() as usize;
            bits[word] &= bits[word] - 1;
            if excluded.contains(&i) {
                continue;
            }
            count(1, 1);
            current = extend_list_batch(&current, &plan.batches[i], Some(scope), &plan.source_spec);
            simples.clear();
            for (c, _, _, _) in &current {
                collect_match_simples(c, &mut simples);
            }
            enqueue(index, &simples, &mut bits, i + 1);
        }
    }
    current
}

// The derivation registry only produces extensions for original targets.
// A direct miss on every simple is conclusive outside functional pseudos.
// Keep all functional pseudos on the ordinary path, including budget checks.
fn independent(list: &[Complex], targets: &FxHashSet<Simple>) -> bool {
    list.iter().all(|c| {
        c.components.iter().all(|part| {
            part.compound
                .simples
                .iter()
                .all(|s| !matches!(s,Simple::Pseudo(p) if p.contains('(')) && !targets.contains(s))
        })
    })
}

type Key = (Rc<Vec<String>>, Vec<bool>, usize);
type Shared = (Rc<[Complex]>, Vec<bool>);
pub(crate) type Memo = RefCell<FxHashMap<Key, Option<Shared>>>;

impl ExtendPlan {
    pub(crate) fn independent_rule(&self, list: &[Complex]) -> bool {
        let Some(targets) = &self.dependencies else {
            return false;
        };
        if list.iter().any(complex_has_placeholder) || !independent(list, targets) {
            return false;
        }
        count(3, 1);
        true
    }

    pub(crate) fn memo_key(
        &self,
        raw: &Rc<Vec<String>>,
        breaks: &[bool],
        base: usize,
    ) -> Option<Key> {
        if !enabled(4) || self.is_empty() || raw.len() > 16 {
            return None;
        }
        count(4, 1);
        Some((Rc::clone(raw), breaks.to_vec(), base))
    }

    pub(crate) fn cached(&self, k: &Key) -> Option<Option<Shared>> {
        let hit = self.memo.borrow().get(k).cloned();
        if hit.is_some() {
            count(5, 1);
        }
        hit
    }

    pub(crate) fn remember(&self, key: Key, result: Option<Shared>) {
        let mut memo = self.memo.borrow_mut();
        if memo.len() < 1024 {
            memo.insert(key, result);
        }
    }
}
