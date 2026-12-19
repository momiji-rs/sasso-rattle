// CSS-only experiment for an application with one namespaced @use on line 1.
// Neither evaluator state nor a reference to the compiler arena survives.
use super::*;
use std::cell::{Cell, RefCell};
use std::rc::Rc;

thread_local! { static VOLATILE: Cell<bool> = const { Cell::new(false) }; }

pub(crate) fn volatile() {
    VOLATILE.with(|v| v.set(true));
}

struct Resolution {
    name: String,
    from: Option<CanonicalUrl>,
    import: bool,
    target: Option<CanonicalUrl>,
}

#[derive(Default)]
struct Trace {
    resolutions: Vec<Resolution>,
    files: Vec<(CanonicalUrl, Option<ImporterResult>)>,
}

struct Recorder {
    fs: FsImporter,
    trace: RefCell<Trace>,
}

impl Importer for Recorder {
    fn canonicalize(
        &self,
        name: &str,
        ctx: &CanonicalizeContext<'_>,
    ) -> Result<Option<CanonicalUrl>, ImporterError> {
        let target = self.fs.canonicalize(name, ctx)?;
        let _paused = arena::pause();
        self.trace.borrow_mut().resolutions.push(Resolution {
            name: name.to_owned(),
            from: ctx.containing_url.cloned(),
            import: ctx.from_import,
            target: target.clone(),
        });
        Ok(target)
    }

    fn load(&self, url: &CanonicalUrl) -> Result<Option<ImporterResult>, ImporterError> {
        let loaded = self.fs.load(url)?;
        let _paused = arena::pause();
        self.trace
            .borrow_mut()
            .files
            .push((url.clone(), loaded.clone()));
        Ok(loaded)
    }
}

impl Trace {
    fn unchanged(&self) -> bool {
        let fs = FsImporter::new(Vec::new());
        let _scope = importer::enter_compile_cache_scope();
        for r in &self.resolutions {
            let ctx = CanonicalizeContext {
                containing_url: r.from.as_ref(),
                from_import: r.import,
            };
            if fs.canonicalize(&r.name, &ctx).ok().as_ref() != Some(&r.target) {
                return false;
            }
        }
        for (url, before) in &self.files {
            match (before, fs.load(url)) {
                (Some(a), Ok(Some(b)))
                    if a.contents == b.contents
                        && a.syntax == b.syntax
                        && a.source_map_url == b.source_map_url => {}
                (None, Ok(None)) => {}
                _ => return false,
            }
        }
        true
    }
}

fn render(
    path: &str,
    style: OutputStyle,
    source: &str,
    importer: &dyn Importer,
) -> Result<String, Error> {
    let opts = Options::default()
        .with_style(style)
        .with_url(path)
        .with_importer(importer)
        .with_warn_handler(Rc::new(|_| {}));
    compile(source, &opts)
}

pub(super) fn full(path: &str, style: OutputStyle, source: &str) -> Result<String, Error> {
    render(path, style, source, &FsImporter::new(Vec::new()))
}

// Allow local Sass expressions and plain style rules. A new expression
// kind, a namespace reference or an effectful directive closes the path.
fn independent(header: &str, tail: &str) -> bool {
    use crate::ast::{Expr, Stmt};
    fn expr(e: &Expr, d: usize, names: &[&str]) -> bool {
        if d >= 32 || stack::check().is_err() {
            return false;
        }
        match e {
            Expr::Number(..) | Expr::Color(_) | Expr::Bool(_) | Expr::Null | Expr::Var { .. } => {
                true
            }
            Expr::Ident(t) | Expr::QuotedString(t) => t.as_plain().is_some(),
            Expr::Paren(inner) | Expr::Unary { operand: inner, .. } => expr(inner, d + 1, names),
            Expr::Binary { lhs, rhs, .. } => expr(lhs, d + 1, names) && expr(rhs, d + 1, names),
            Expr::List { items, .. } => items.iter().all(|item| expr(item, d + 1, names)),
            // Bare calls can resolve only to functions declared by this
            // application. A namespaced @use never injects bare members.
            Expr::Func(f) => {
                f.module.is_none()
                    && names.contains(&f.name.as_str())
                    && f.args
                        .iter()
                        .all(|a| !a.splat && expr(&a.value, d + 1, names))
            }
            _ => false,
        }
    }
    fn block(stmts: &[Stmt], d: usize, names: &[&str]) -> bool {
        if d >= 32 || stack::check().is_err() {
            return false;
        }
        stmts.iter().all(|s| match s {
            Stmt::Rule(r) => r.selector.as_plain().is_some() && block(&r.body, d + 1, names),
            Stmt::Decl {
                property, value, ..
            } => property.as_plain().is_some() && expr(value, 0, names),
            Stmt::VarDecl(v) => {
                !v.is_global && !v.is_default && v.namespace.is_none() && expr(&v.value, 0, names)
            }
            Stmt::FunctionDef(f) => {
                d == 0
                    && f.params.rest.is_none()
                    && f.params.params.iter().all(|p| p.default.is_none())
                    && block(&f.body, d + 1, &[])
            }
            Stmt::Return(e) => expr(e, 0, names),
            _ => false,
        })
    }
    if !tail.is_ascii() || !header.starts_with("@use ") || !header.ends_with(';') {
        return false;
    }
    let _stack = stack::enter(Options::default().effective_stack_limit());
    let Ok(prefix) = parser::parse(header) else {
        return false;
    };
    let [Stmt::Use(u)] = prefix.stmts.as_ref() else {
        return false;
    };
    if u.star || !u.config.is_empty() || u.namespace.is_none() {
        return false;
    }
    let Ok(sheet) = parser::parse(tail) else {
        return false;
    };
    let mut names = Vec::new();
    for stmt in sheet.stmts.iter() {
        if !block(std::slice::from_ref(stmt), 0, &names) {
            return false;
        }
        if let Stmt::FunctionDef(f) = stmt {
            if f.name == "if" || !f.name.bytes().all(|c| c.is_ascii_alphabetic()) {
                return false;
            }
            names.push(f.name.as_str());
        }
    }
    true
}

struct Snapshot {
    header: String,
    prefix: String,
    trace: Trace,
}

pub(super) struct Session<'a> {
    path: &'a str,
    style: OutputStyle,
    entry: Option<Snapshot>,
}

impl<'a> Session<'a> {
    pub(super) fn new(path: &'a str, style: OutputStyle) -> Self {
        Self {
            path,
            style,
            entry: None,
        }
    }

    pub(super) fn update(&mut self, source: &str) -> Result<(String, bool), Error> {
        let Some((header, tail)) = source.split_once('\n').filter(|(h, t)| independent(h, t))
        else {
            self.entry = None;
            return full(self.path, self.style, source).map(|css| (css, false));
        };
        VOLATILE.with(|v| v.set(false));
        // A successful, nonempty standalone tail must serialize starting
        // with a class rule. Never cache an empty join or a charset change.
        let suffix = full(self.path, self.style, tail)
            .ok()
            .filter(|s| s.starts_with('.') && s.is_ascii() && !VOLATILE.with(Cell::get));
        if let (Some(prev), Some(css)) = (&self.entry, &suffix) {
            if prev.header == header && prev.trace.unchanged() {
                let mut out = String::with_capacity(prev.prefix.len() + css.len());
                out.push_str(&prev.prefix);
                out.push_str(css);
                return Ok((out, true));
            }
        }
        self.entry = None;
        let recorder = Recorder {
            fs: FsImporter::new(Vec::new()),
            trace: RefCell::default(),
        };
        let css = render(self.path, self.style, source, &recorder)?;
        if !VOLATILE.with(Cell::get) {
            if let Some(prefix) = suffix.as_ref().and_then(|s| css.strip_suffix(s.as_str())) {
                self.entry = Some(Snapshot {
                    header: header.to_owned(),
                    prefix: prefix.to_owned(),
                    trace: recorder.trace.into_inner(),
                });
            }
        }
        Ok((css, false))
    }
}
