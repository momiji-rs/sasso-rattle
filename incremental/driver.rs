#[cfg(not(test))]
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
            let (css, hit) = session.update(&source).unwrap();
            println!("{} {}", usize::from(hit), css.len());
            print!("{css}");
            std::io::stdout().flush().unwrap();
        }
        return;
    }
    let source = std::fs::read_to_string(&path).unwrap();
    let next = std::fs::read_to_string(format!("{path}.edit")).unwrap();
    let mut run = |s: &str, measured: bool| match mode.trim_end_matches("-c") {
        "full" => edit::full(&path, style, s).unwrap(),
        "cold" => edit::Session::new(&path, style).update(s).unwrap().0,
        "warm" => {
            let (css, hit) = session.update(s).unwrap();
            assert_eq!(measured, hit);
            css
        }
        _ => panic!("unknown mode"),
    };
    let initial = run(&source, false);
    #[cfg(call_counts)]
    report();
    let start = std::time::Instant::now();
    for i in 0..count {
        let s = if i % 2 == 0 { &next } else { &source };
        drop(std::hint::black_box(run(std::hint::black_box(s), true)));
    }
    if count == 0 {
        println!("{}", initial.len());
    } else {
        eprintln!("{}", start.elapsed().as_nanos());
    }
    print!("{initial}");
}
