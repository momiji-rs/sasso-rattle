// In a one-shot store, collect_extenders reads only exact target matches.
// Borrow an intact span of the original registry so matched cells and order
// are identical. Fall back on scattered entries, cross-target break flags
// and pseudos that could re-enter the worklist with additional selectors.
type Spans = FxHashMap<Simple, Option<std::ops::Range<usize>>>;

impl ExtendPlan {
    fn direct_store(&self, list: &[Complex]) -> &[Extension] {
        let full = &self.registry[..];
        if !enabled(8) || list.len() != 1 || list[0].components.len() != 1 {
            return full;
        }
        let [simple @ Simple::Class(_)] = list[0].components[0].compound.simples.as_slice() else {
            return full;
        };
        let spans = self.spans.get_or_init(|| {
            let mut map = Spans::default();
            for (i, e) in full.iter().enumerate() {
                if e.extender_breaks.iter().any(|&b| b)
                    || e.extenders.iter().any(complex_has_selector_pseudo)
                {
                    return None;
                }
                let target = e.target.as_ref()?;
                let span = map.entry(target.clone()).or_insert(Some(i..i));
                match span {
                    Some(r) if r.end == i => r.end += 1,
                    _ => *span = None,
                }
            }
            Some(map)
        });
        let Some(Some(range)) = spans.as_ref().and_then(|map| map.get(simple)) else {
            return full;
        };
        if OBSERVE.get() {
            DIRECT.set(DIRECT.get() + 1);
        }
        &full[range.clone()]
    }
}

thread_local! {
    static DIRECT: Cell<usize> = const { Cell::new(0) };
}
