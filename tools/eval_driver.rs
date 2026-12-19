// Appended to the pinned compiler root so the benchmark can use its private AST.
#[cfg(feature = "arena")]
#[global_allocator]
static ALLOC: arena::ScopedAlloc = arena::ScopedAlloc;

fn evaluate(sheet: &ast::Stylesheet, options: &Options<'_>) -> Result<Vec<eval::OutNode>, Error> {
    let _cache = importer::enter_compile_cache_scope();
    let mut ev = eval::Evaluator::new(eval::EvalOptions {
        style: options.style,
        importer: options.importer,
        functions: &options.functions,
        cwd: options.cwd,
        canonical_cwd: options.canonical_cwd,
        source: "",
        url: "",
        anonymous_entry: false,
        glyphs: diag::GlyphSet::Unicode,
        warn: None,
        quiet_deps: None,
        silenced_deprecations: &options.silenced_deprecations,
        plain_css: false,
        source_map: false,
    });
    let mut out = Vec::new();
    ev.eval_sheet(sheet, &mut out)?;
    Ok(out)
}

fn main() {
    use std::hint::black_box;
    use std::time::Instant;
    let mut args = std::env::args().skip(1);
    let mode = args.next().unwrap();
    let input = std::fs::read_to_string(args.next().unwrap()).unwrap();
    let count = args.next().unwrap().parse::<usize>().unwrap();
    let style = if mode.ends_with("-c") {
        OutputStyle::Compressed
    } else {
        OutputStyle::Expanded
    };
    let options = Options::default().with_style(style);
    let output;
    let elapsed;
    if mode == "eval" || mode == "eval-c" {
        // The AST can retain cached call facts between evaluations. Keep its
        // entire lifetime outside the CLI allocator's per-compile scope.
        assert!(!cfg!(feature = "arena"));
        let _stack = stack::enter(options.effective_stack_limit());
        let sheet = parser::parse(&input).unwrap();
        eval::validate_declarations(&sheet).unwrap();
        let warm = evaluate(&sheet, &options).unwrap();
        output = emit::emit(&warm, style, options.charset);
        drop(warm);
        let start = Instant::now();
        for _ in 0..count {
            drop(black_box(evaluate(black_box(&sheet), &options).unwrap()));
        }
        elapsed = start.elapsed();
        let final_nodes = evaluate(&sheet, &options).unwrap();
        assert_eq!(emit::emit(&final_nodes, style, options.charset), output);
    } else {
        assert!(mode == "compile" || mode == "compile-c");
        output = compile(&input, &options).unwrap();
        let start = Instant::now();
        for _ in 0..count {
            drop(black_box(compile(black_box(&input), &options).unwrap()));
        }
        elapsed = start.elapsed();
        assert_eq!(compile(&input, &options).unwrap(), output);
    }
    if count == 0 {
        print!("{}\n{}", output.len(), output);
    } else {
        eprintln!("{}", elapsed.as_nanos());
        print!("{}", output);
    }
}
