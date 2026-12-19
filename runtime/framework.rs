// File imports enabled. Each compile gets a fresh FsImporter.
#[global_allocator]
static ALLOC: ScopedAlloc = ScopedAlloc;

fn main() {
    let mut args = std::env::args().skip(1);
    let mode = args.next().unwrap();
    let path = args.next().unwrap();
    let count = args.next().unwrap().parse::<usize>().unwrap();
    let source = std::fs::read_to_string(&path).unwrap();
    let style = match mode.as_str() {
        "compile" => OutputStyle::Expanded,
        "compile-c" => OutputStyle::Compressed,
        _ => panic!("unknown style"),
    };
    let run = || {
        let importer = FsImporter::new(Vec::new());
        let options = Options::default()
            .with_style(style)
            .with_url(&path)
            .with_importer(&importer);
        compile(std::hint::black_box(&source), &options).unwrap()
    };
    let css = run();
    let start = std::time::Instant::now();
    for _ in 0..count {
        drop(std::hint::black_box(run()));
    }
    if count == 0 {
        println!("{}", css.len());
    } else {
        eprintln!("{}", start.elapsed().as_nanos());
    }
    print!("{}", css);
}
