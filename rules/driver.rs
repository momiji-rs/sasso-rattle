// Debug-only selector assertions retain keys in TLS across compilations.
// Use System there so no retained debug data can outlive an arena reset.
#[cfg(not(any(test, debug_assertions)))]
#[global_allocator]
static ALLOC: ScopedAlloc = ScopedAlloc;

fn main() {
    use std::io::{BufRead, Write};
    let mut args = std::env::args().skip(1);
    let mode = args.next().unwrap();
    let path = args.next().unwrap();
    let count: usize = args.next().unwrap().parse().unwrap();
    let style = if mode.ends_with("-c") {
        OutputStyle::Compressed
    } else {
        OutputStyle::Expanded
    };
    let mut session = edit::Session::new(&path, style);
    if mode.starts_with("watch") {
        for line in std::io::stdin().lock().lines() {
            let source = std::fs::read_to_string(line.unwrap()).unwrap();
            let (css, stats) = session.update(&source).unwrap();
            println!(
                "{} {} {} {}",
                stats.modules,
                stats.rules,
                usize::from(stats.fallback),
                css.len()
            );
            print!("{css}");
            std::io::stdout().flush().unwrap();
        }
        return;
    }
    let before = std::fs::read_to_string(&path).unwrap();
    let after = std::fs::read_to_string(format!("{path}.edit")).unwrap();
    let mut run = |source: &str, measured: bool| match mode.trim_end_matches("-c") {
        "full" => edit::full(&path, style, source).unwrap(),
        "cold" => edit::Session::new(&path, style).update(source).unwrap().0,
        "warm" | "reload" | "tail" => {
            let reload = mode.starts_with("reload");
            if mode.starts_with("tail") {
                session.discard_rows();
            }
            let (css, stats) = session.update(source).unwrap();
            assert!(!stats.fallback && stats.modules == usize::from(!measured || reload));
            css
        }
        _ => panic!("unknown mode"),
    };
    let initial = run(&before, false);
    let start = std::time::Instant::now();
    for i in 0..count {
        let s = if i % 2 == 0 { &after } else { &before };
        drop(std::hint::black_box(run(std::hint::black_box(s), true)));
    }
    if count == 0 {
        println!("{}", initial.len());
    } else {
        eprintln!("{}", start.elapsed().as_nanos());
    }
    print!("{initial}");
}
