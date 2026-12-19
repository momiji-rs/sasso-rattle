// A raw selector list already has separate entries and line-break flags.
// Keep both unchanged only when the current plan proves every entry is
// canonical and misses all targets. Never split text on commas here.
impl ExtendPlan {
    pub(crate) fn unrelated_list(&self, raw: &[String]) -> bool {
        if raw.len() < 2 {
            return false;
        }
        let Some(targets) = &self.output_targets else {
            return false;
        };
        #[cfg(list_counts)]
        crate::probe("lists", "checked", 0);
        for selector in raw {
            #[cfg(list_counts)]
            crate::probe("lists", "entries", 0);
            if !targets.misses(selector) {
                return false;
            }
        }
        #[cfg(list_counts)]
        crate::probe("lists", "kept", 0);
        true
    }
}
