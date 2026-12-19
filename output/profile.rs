// Timers live only in the observation build. Sum setup and teardown
// around each mixin but exclude its body to avoid counting nested calls twice.
thread_local! {
    static TIMES: std::cell::Cell<[u64; 7]> = const { std::cell::Cell::new([0;7]) };
}
struct Clock(usize, std::time::Instant);
impl Clock {
    fn start(i: usize) -> Self {
        Self(i, std::time::Instant::now())
    }
}
impl Drop for Clock {
    fn drop(&mut self) {
        let mut times = TIMES.get();
        times[self.0] += self.1.elapsed().as_nanos() as u64;
        TIMES.set(times);
    }
}
