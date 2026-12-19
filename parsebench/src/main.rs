#![allow(dead_code)]
#[cfg(feature = "arena")]
#[path = "upstream/arena.rs"]
mod arena;
#[path = "upstream/ast.rs"]
mod ast;
#[path = "upstream/error.rs"]
mod error;
#[path = "upstream/parser/mod.rs"]
mod parser;
#[path = "upstream/scanner.rs"]
mod scanner;
#[path = "upstream/selector.rs"]
mod selector;
#[path = "upstream/stack.rs"]
mod stack;
#[path = "upstream/value.rs"]
mod value;
#[cfg(feature = "arena")]
#[global_allocator]
static ALLOC: arena::ScopedAlloc = arena::ScopedAlloc;

#[cfg(not(feature = "arena"))]
mod arena {
    pub fn pause() {}
}
// Parsing leaves the lazy builtin dispatch cache empty. Keep its field layout.
mod builtins {
    #[derive(Default, Debug, PartialEq)]
    pub(crate) struct Dispatch {
        global: Option<&'static ()>,
        start: u8,
    }
}

use std::hint::black_box;
use std::time::Instant;

fn main() {
    let mut args = std::env::args().skip(1);
    let mode = args.next().unwrap();
    let input = std::fs::read_to_string(args.next().unwrap()).unwrap();
    let count = args.next().unwrap().parse::<usize>().unwrap();
    let _guard = stack::enter(stack::DEFAULT_LIMIT);
    #[cfg(feature = "arena")]
    assert!(mode == "check" || mode == "parse");
    #[cfg(feature = "arena")]
    let scope = arena::Scope::enter();
    let warm = parser::parse(&input);
    if mode == "check" {
        // Keep stdout and formatting buffers outside the scoped allocator.
        let _paused = arena::pause();
        println!("{:?}", warm);
        return;
    }
    let sheet = warm.unwrap();
    if mode == "memory" {
        let mut trees = Vec::with_capacity(count + 1);
        trees.push(sheet);
        let before = rss();
        for _ in 0..count {
            trees.push(parser::parse(black_box(&input)).unwrap());
        }
        let after = rss();
        black_box(&trees);
        println!("{} {}", before, after);
        return;
    }
    assert_eq!(mode, "parse");
    let stmts = sheet.stmts.len();
    drop(sheet);
    #[cfg(feature = "arena")]
    drop(scope);
    let output = stmts.to_string();
    if count == 0 {
        print!("{}\n{}", output.len(), output);
        return;
    }
    let start = Instant::now();
    for _ in 0..count {
        #[cfg(feature = "arena")]
        let _scope = arena::Scope::enter();
        drop(black_box(parser::parse(black_box(&input)).unwrap()));
    }
    eprintln!("{}", start.elapsed().as_nanos());
    print!("{}", output);
}

fn rss() -> usize {
    let status = std::fs::read_to_string("/proc/self/smaps_rollup").unwrap();
    let line = status.lines().find(|s| s.starts_with("Rss:")).unwrap();
    line.split_whitespace().nth(1).unwrap().parse().unwrap()
}
