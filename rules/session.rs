// Appended to the shared Recorder, Trace and full-compile helpers of experiment 08.
use crate::value::{Number, SassStr, Value};

struct Library {
    source: String,
    trace: Trace,
    #[cfg(export_snapshot)]
    exports: Exports,
    prefix: String,
    bindings: Vec<Value>,
}

struct Row {
    source: String,
    reads: Mask,
    css: String,
}

struct State {
    library: Library,
    plan: Plan,
    rows: Vec<Row>,
}

// Rebuild every reference-counted field on the current allocator. With
// allocation paused this detaches scalars from the compile arena. On entry
// the same copy keeps captured arena cycles from retaining System values.
pub(crate) fn freeze(v: Value) -> Option<Value> {
    Some(match v {
        Value::Number(n) if !n.has_complex_units() => {
            Value::Number(Number::with_unit(n.value, n.unit()))
        }
        Value::Bool(b) => Value::Bool(b),
        Value::Str(s) => Value::Str(SassStr {
            text: Rc::from(s.text.as_ref()),
            quoted: s.quoted,
        }),
        Value::Color(c) => Value::Color(crate::value::Color {
            r: c.r,
            g: c.g,
            b: c.b,
            a: c.a,
            repr: c.repr.as_deref().map(Rc::from),
            modern: c.modern.as_ref().map(|m| Box::new((**m).clone())),
        }),
        _ => return None,
    })
}

fn same(a: &Value, b: &Value) -> bool {
    match (a, b) {
        (Value::Number(x), Value::Number(y)) => {
            x.value.to_bits() == y.value.to_bits() && x.unit() == y.unit()
        }
        (Value::Bool(x), Value::Bool(y)) => x == y,
        (Value::Str(x), Value::Str(y)) => x.text == y.text && x.quoted == y.quoted,
        (Value::Color(x), Value::Color(y)) => {
            let bits = |m: &crate::value::ModernColor| {
                (
                    m.channels.map(|c| c.map(f64::to_bits)),
                    m.alpha.map(f64::to_bits),
                )
            };
            x == y
                && [x.r, x.g, x.b, x.a].map(f64::to_bits) == [y.r, y.g, y.b, y.a].map(f64::to_bits)
                && x.modern.as_deref().map(bits) == y.modern.as_deref().map(bits)
        }
        _ => false,
    }
}

pub(super) struct Session<'a> {
    path: &'a str,
    style: OutputStyle,
    state: Option<State>,
}

#[derive(Default, Debug, Clone, Copy)]
pub(super) struct Stats {
    pub modules: usize,
    pub rules: usize,
    pub fallback: bool,
}

impl<'a> Session<'a> {
    pub(super) fn new(path: &'a str, style: OutputStyle) -> Self {
        Self {
            path,
            style,
            state: None,
        }
    }

    // Execute in the pinned compiler. The only two callers copy isolated
    // scalars or CSS bytes out before the scoped arena is dropped.
    fn evaluate<T>(
        &self,
        source: &str,
        fs: &dyn Importer,
        seed: Option<(&Plan, &[Value])>,
        collect: impl FnOnce(&mut eval::Evaluator<'_>, &[eval::OutNode]) -> Option<T>,
    ) -> Option<T> {
        let _arena = arena::Scope::enter();
        let _canon = importer::enter_compile_cache_scope();
        let sheet = parser::parse(source).ok()?;
        eval::validate_declarations(&sheet).ok()?;
        let handler: WarnHandler = Rc::new(|_| {});
        let mut ev = eval::Evaluator::new(eval::EvalOptions {
            style: self.style,
            importer: Some(fs),
            functions: &[],
            cwd: None,
            canonical_cwd: None,
            source,
            url: self.path,
            anonymous_entry: false,
            glyphs: diag::GlyphSet::Unicode,
            warn: Some(&handler),
            quiet_deps: None,
            silenced_deprecations: &[],
            plain_css: false,
            source_map: false,
        });
        if let Some((plan, bindings)) = seed {
            for (d, v) in plan.defs.iter().zip(bindings) {
                ev.set_local(&d.name, freeze(v.clone())?, Default::default());
            }
        }
        let mut out = Vec::new();
        ev.eval_sheet(&sheet, &mut out).ok()?;
        collect(&mut ev, &out)
    }

    fn load(&self, source: String, plan: &Plan) -> Option<Library> {
        let recorder = Recorder {
            fs: FsImporter::new(Vec::new()),
            trace: RefCell::default(),
        };
        VOLATILE.with(|v| v.set(false));
        // A real class rule lets the native emitter decide the exact boundary,
        // including module blank lines, semicolons and charset output.
        let marker = ".probe { z-index: 1; }";
        let suffix = full(self.path, self.style, marker).ok()?;
        #[cfg(export_snapshot)]
        let mut exports = Exports::default();
        let (prefix, bindings) =
            self.evaluate(&format!("{source}{marker}"), &recorder, None, |ev, out| {
                if VOLATILE.with(Cell::get) {
                    return None;
                }
                let css = emit::emit(out, self.style, true);
                let _system = arena::pause();
                let prefix = css.strip_suffix(&suffix)?.to_owned();
                let bindings = plan.defs[..plan.exports]
                    .iter()
                    .map(|d| freeze(ev.lookup(&d.name)?))
                    .collect::<Option<Vec<_>>>()?;
                #[cfg(export_snapshot)]
                {
                    exports = ev.capture_exports(&plan.module);
                }
                Some((prefix, bindings))
            })?;
        Some(Library {
            source,
            trace: recorder.trace.into_inner(),
            #[cfg(export_snapshot)]
            exports,
            prefix,
            bindings,
        })
    }

    fn run(&mut self, source: &str) -> Option<(String, Stats)> {
        if !source.is_ascii()
            || source.contains("/*")
            || source.contains("//")
            || source.contains('\\')
        {
            return None;
        }
        let _stack = stack::enter(Options::default().effective_stack_limit());
        let mut lines = source.lines();
        let header = lines.next()?;
        let lines = lines.collect::<Vec<_>>();
        let split = lines.iter().position(|l| l.starts_with('.'))?;
        let plan = Plan::parse(header, &lines[..split])?;
        let rules = &lines[split..];
        let mut stats = Stats::default();
        let mut input = format!("{header}\n");
        for d in &plan.defs[..plan.exports] {
            input.push_str(&d.text);
            input.push('\n');
        }
        let old = self.state.take();
        let compatible = old
            .as_ref()
            .is_some_and(|prev| prev.plan.same_layout(&plan));
        let mut dirty = 0;
        let mut fresh = None;
        let mut rebound: Option<Vec<Value>> = None;
        if let Some(prev) = &old {
            let lib = &prev.library;
            if lib.source == input && lib.trace.unchanged() {
                // Keep the current bindings, including unsupported functions.
            } else {
                #[cfg(export_snapshot)]
                if lib.source != input
                    && lib.source.lines().next() == Some(header)
                    && lib.trace.unchanged()
                {
                    rebound = lib.exports.bind(self, prev, &plan);
                }
                if rebound.is_none() {
                    fresh = Some(self.load(input.clone(), &plan)?);
                }
            }
        } else {
            fresh = Some(self.load(input.clone(), &plan)?);
        }
        stats.modules = usize::from(fresh.is_some());
        let changed = rebound
            .as_ref()
            .or_else(|| fresh.as_ref().map(|lib| &lib.bindings));
        if let (Some(next), Some(prev)) = (changed, old.as_ref().filter(|_| compatible)) {
            for (i, (a, b)) in prev.library.bindings.iter().zip(next).enumerate() {
                if !same(a, b) {
                    dirty |= 1 << i;
                }
            }
        }
        if let Some(prev) = old.as_ref().filter(|_| compatible) {
            for (i, d) in plan.defs.iter().enumerate().skip(plan.exports) {
                if d.text != prev.plan.defs[i].text || d.reads & dirty != 0 {
                    dirty |= 1 << i;
                }
            }
        }
        let (mut library, mut rows) = match old {
            Some(s) => (fresh.unwrap_or(s.library), s.rows),
            None => (fresh?, Vec::new()),
        };
        if let Some(bindings) = rebound.take() {
            library.bindings = bindings;
            library.source = input;
        }
        if !compatible {
            rows.clear();
        }
        rows.truncate(rules.len());
        let mut todo = Vec::new();
        let mut batch = String::new();
        for d in &plan.defs[plan.exports..] {
            batch.push_str(&d.text);
            batch.push('\n');
        }
        // A changed definition must still evaluate even if no rule reads it.
        let defs_changed = !compatible || dirty != 0;
        for (i, &text) in rules.iter().enumerate() {
            if rows.get(i).is_some_and(|r| r.source == text) {
                if rows[i].reads & dirty == 0 {
                    continue;
                }
            } else {
                let row = Row {
                    source: text.to_owned(),
                    reads: plan.rule(text)?,
                    css: String::new(),
                };
                if i == rows.len() {
                    rows.push(row);
                } else {
                    rows[i] = row;
                }
            }
            todo.push(i);
            batch.push_str(text);
            batch.push('\n');
        }
        stats.rules = todo.len();
        if !todo.is_empty() || defs_changed {
            self.evaluate(
                &batch,
                &FsImporter::new(Vec::new()),
                Some((&plan, &library.bindings)),
                |_, out| {
                    let mut indices = todo.iter();
                    for node in out {
                        match node {
                            eval::OutNode::Blank | eval::OutNode::GroupEnd => continue,
                            eval::OutNode::Rule { .. } => {
                                let css = emit::emit(std::slice::from_ref(node), self.style, false);
                                if !css.starts_with('.') || !css.is_ascii() {
                                    return None;
                                }
                                let _system = arena::pause();
                                rows[*indices.next()?].css = css.as_str().to_owned();
                            }
                            _ => return None,
                        }
                    }
                    indices.next().is_none().then_some(())
                },
            )?;
        }
        let sep = if self.style == OutputStyle::Expanded {
            "\n\n"
        } else {
            ""
        };
        let size = rows.iter().map(|r| r.css.len() + sep.len()).sum::<usize>();
        let mut result = String::with_capacity(library.prefix.len() + size);
        result.push_str(&library.prefix);
        for (i, row) in rows.iter().enumerate() {
            if i > 0 {
                result.push_str(sep);
            }
            result.push_str(&row.css);
        }
        self.state = Some(State {
            library,
            plan,
            rows,
        });
        Some((result, stats))
    }

    // Control for the value of fine-grained reuse with a warm library.
    pub(super) fn discard_rows(&mut self) {
        if let Some(prev) = &mut self.state {
            prev.rows.clear();
        }
    }

    pub(super) fn update(&mut self, source: &str) -> Result<(String, Stats), Error> {
        if let Some(result) = self.run(source) {
            return Ok(result);
        }
        self.state = None;
        full(self.path, self.style, source).map(|css| {
            (
                css,
                Stats {
                    fallback: true,
                    ..Stats::default()
                },
            )
        })
    }
}
