// The trace hooks live in a build-only copy of sasso-core.
use sasso_core::{compile_with_source_map, Options, ScopedAlloc};
use std::rc::Rc;

#[global_allocator]
static GLOBAL: ScopedAlloc = ScopedAlloc;

fn main() {
    let path = std::env::args().nth(1).unwrap();
    let source = std::fs::read_to_string(&path).unwrap();
    let options = Options::default()
        .with_url(&path)
        .with_warn_handler(Rc::new(|_| {}));
    // Initialize stdout's persistent line buffer outside the scoped arena.
    let _stdout = std::io::stdout().lock();
    compile_with_source_map(&source, &options).unwrap();
}
