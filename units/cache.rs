// Cache only after all closure, argument, shadowing and diagnostic guards.
// Each closure has its own immutable default values and compiled program.
#[cfg(kernel_cache)]
impl Plan {
    fn invoke(&self, r: &mut [f64], _name: &str) -> Option<f64> {
        if self.arity > 3 || !self.colors.is_empty() {
            return (self.kernel)(r, crate::value::fuzzy_eq);
        }
        let mut key = [0; 3];
        for (slot, value) in key.iter_mut().zip(&r[..self.arity]) {
            *slot = value.to_bits();
        }
        if let Some(value) = self.results.borrow().get(&key) {
            #[cfg(units_counts)]
            crate::probe("reuse", _name, 0);
            return Some(*value);
        }
        let value = (self.kernel)(r, crate::value::fuzzy_eq)?;
        let mut results = self.results.borrow_mut();
        if results.len() < 256 {
            results.insert(key, value);
        }
        #[cfg(units_counts)]
        crate::probe("computed", _name, 0);
        Some(value)
    }
}
