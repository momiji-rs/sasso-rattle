// Exclusive time. Charge nested work to its most specific region.
thread_local! {
    static STAGES: std::cell::Cell<[u64; 9]> = const { std::cell::Cell::new([0;9]) };
    static CALLS: std::cell::Cell<[u64; 9]> = const { std::cell::Cell::new([0;9]) };
    static ACTIVE: std::cell::Cell<Option<usize>> = const { std::cell::Cell::new(None) };
}
struct Region(usize, Option<usize>, std::time::Instant);
impl Region {
    fn enter(i: usize) -> Self {
        let mut counts = CALLS.get();
        counts[i] += 1;
        CALLS.set(counts);
        Self(i, ACTIVE.replace(Some(i)), std::time::Instant::now())
    }
}
impl Drop for Region {
    fn drop(&mut self) {
        let delta = self.2.elapsed().as_nanos() as u64;
        let mut times = STAGES.get();
        times[self.0] = times[self.0].wrapping_add(delta);
        if let Some(parent) = self.1 {
            times[parent] = times[parent].wrapping_sub(delta);
        }
        STAGES.set(times);
        ACTIVE.set(self.1);
    }
}
