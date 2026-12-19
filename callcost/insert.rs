impl Evaluator<'_> {
    fn set_one(&self, mut map: Map, key: Value, value: Value, target: Option<&str>) -> Value {
        #[cfg(set_reuse)]
        if let Some(name) = target {
            // Key/value evaluation can read, alias or rebind the map. Only
            // inspect the destination afterwards. Never borrow across Sass
            // evaluation. The ordinary assignment still records the result.
            if Rc::strong_count(&map.entries) == 2 && Rc::weak_count(&map.entries) == 0 {
                for frame in self.scopes.iter().skip(1).rev() {
                    let mut frame = frame.borrow_mut();
                    let Some(binding) = frame.get_mut(name) else {
                        continue;
                    };
                    if let Value::Map(local) = binding {
                        if Rc::ptr_eq(&map.entries, &local.entries) {
                            drop(map);
                            #[cfg(cost_counts)]
                            crate::probe("reuse", "wrapper:map:set", 0);
                            local.insert(key, value);
                            return Value::Map(local.clone());
                        }
                    }
                    break;
                }
            }
        }
        let _ = target;
        #[cfg(cost_counts)]
        crate::probe("moved", "wrapper:map:set", 0);
        map.insert(key, value);
        Value::Map(map)
    }
}
