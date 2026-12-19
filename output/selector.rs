// Added inside the selector module. This index only proves negatives for
// one canonical ASCII selector. General syntax still needs parse + render.
struct Targets(crate::fxhash::FxHashSet<String>);

impl Targets {
    fn build(extensions: &[Extension]) -> Option<Self> {
        if extensions.is_empty() || !crate::eval::output::enabled(1) {
            return None;
        }
        let mut names = crate::fxhash::FxHashSet::default();
        for e in extensions {
            match e.target.as_ref()? {
                Simple::Class(s) | Simple::Id(s) | Simple::Type(s) if !s.contains('\\') => {
                    names.insert(e.target.as_ref()?.render());
                }
                Simple::Placeholder(_) => {}
                _ => return None,
            }
        }
        Some(Self(names))
    }

    fn misses(&self, selector: &str) -> bool {
        // A space joins descendants. A dot or hash starts another simple
        // selector in the same compound. No escaping, commas or functions.
        for compound in selector.split(' ') {
            let mut s = compound;
            if s.is_empty() {
                return false;
            }
            while !s.is_empty() {
                let start = usize::from(matches!(s.as_bytes()[0], b'.' | b'#' | b':'));
                let mut end = start;
                for &c in &s.as_bytes()[start..] {
                    match c {
                        b'a'..=b'z' | b'A'..=b'Z' | b'0'..=b'9' | b'-' | b'_' => end += 1,
                        b'.' | b'#' | b':' => break,
                        _ => return false,
                    }
                }
                if end == start || self.0.contains(&s[..end]) {
                    return false;
                }
                s = &s[end..];
            }
        }
        true
    }
}

impl ExtendPlan {
    pub(crate) fn unrelated(&self, selector: &str) -> bool {
        self.output_targets
            .as_ref()
            .is_some_and(|index| index.misses(selector))
    }
}
