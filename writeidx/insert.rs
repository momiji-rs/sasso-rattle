// Called after set_one has checked the binding and dropped the argument.
// The vector belongs to the local map alone. Read caches may still remember
// its identity, including cached negative answers for the key being written.
#[cfg(write_index)]
impl Evaluator<'_> {
    pub(super) fn insert_local(&self, map: &mut Map, key: Value, value: Value) {
        if map.entries.len() < 64
            || !matches!(&key, Value::Str(_))
            || !ENABLED.get()
            || self.in_plain_css
            || self.in_supports_declaration
            || self.options.source_map
        {
            map.insert(key, value);
            return;
        }

        // Use the read path's scan budget. It only builds the table after
        // three vectors' worth of comparisons on the same allocation.
        let found = self.key_position(map, &key);
        let mut state = self.key_positions.borrow_mut();
        let cache = state
            .as_mut()
            .expect("eligible string lookup installed a cache");
        debug_assert!(cache.entries.ptr_eq(&Rc::downgrade(&map.entries)));
        debug_assert_eq!(Rc::strong_count(&map.entries), 1);

        // Only this cache will be brought up to date. Drop its weak handle
        // before make_mut so the index itself never forces reallocation.
        // Other weak references must detach, even when replacing a value.
        cache.entries = Weak::new();
        #[cfg(cost_counts)]
        crate::probe(
            if cache.ready { "indexed" } else { "scanned" },
            "wrapper:map:set",
            0,
        );
        let entries = Rc::make_mut(&mut map.entries);
        if let Some(i) = found {
            entries[i].1 = value;
            #[cfg(cost_counts)]
            crate::probe("overwrite", "wrapper:map:set", 0);
        } else {
            if cache.ready {
                let Value::Str(s) = &key else { unreachable!() };
                cache.strings.insert(Rc::clone(&s.text), entries.len());
            }
            entries.push((key, value));
        }
        cache.entries = Rc::downgrade(&map.entries);
    }
}
