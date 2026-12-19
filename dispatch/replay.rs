// Capture the source at the parser boundary, including re-parses and imports.
// The owned copy must survive the warm-up compile's arena reset.
type Input = (String, bool, bool);
thread_local! {
    static SOURCES: std::cell::RefCell<Option<Vec<Input>>> = const { std::cell::RefCell::new(None) };
}
fn capture(src: &str, plain_css: bool, indented: bool) {
    SOURCES.with(|cell| {
        if let Some(files) = cell.borrow_mut().as_mut() {
            let _pause = arena::pause();
            files.push((src.to_owned(), plain_css, indented));
        }
    });
}

fn replay(files: &[Input]) -> usize {
    let _scope = arena::Scope::enter();
    let _stack = stack::enter(Options::default().effective_stack_limit());
    let mut stmts = 0;
    for (text, css, indented) in files {
        let tree = parser::parse_inner(std::hint::black_box(text), *css, *indented).unwrap();
        stmts += std::hint::black_box(tree).stmts.len();
    }
    stmts
}
