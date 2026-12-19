"""Lower experiment 35's guarded contrast plan over a map into one scan."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "scan-src"
shutil.copytree(BUILD / "contrast-src", dest, dirs_exist_ok=True)
shutil.copy(ROOT / "scan/plan.rs", dest / "eval/scan.rs")
replace(dest, "framework.rs", "eval::contrast::configure(&mode);", "eval::scan::configure(&mode);")
for anchor, addition in (
    ("pub(crate) mod contrast;", "pub(crate) use contrast::scan;"),
    ("shades: shades::Shades,", "projection: Option<Box<scan::Projection>>,"),
    ("shades: Default::default(),", "projection: None,"),
):
    replace(dest, "eval/mod.rs", anchor, anchor + "\n    " + addition)
# The plan borrows the already-validated branch structure for this loop.
replace(dest, "eval/contrast.rs", "use super::*;",
        'use super::*;\n#[path = "scan.rs"] pub(crate) mod scan;')
replace(dest, "eval/intrinsic.rs", "fn hsl(ev:", "pub(super) fn hsl(ev:")
replace(dest, "eval/shades.rs", """        cache.current(f)?;
        let key = identity(&c);""", """        self.cached_color(f, cache, c)
    }

    pub(super) fn cached_color(&self, f: &UserCallable, cache: &memo::Cache,
        c: Rc<crate::value::Color>) -> Option<Value> {
        cache.current(f)?;
        let key = identity(&c);""")
replace(dest, "eval/mod.rs", """                    for i in 0..n {
                        self.bind_each(&e.vars, &items, i, span);""",
        """                    let mut start = 0;
                    if let Some(p) = &plan {
                        result = p.scan(self, &e.vars, &items, parents, sink, &mut start);
                    }
                    for i in start..n {
                        if result.is_err() {break;}
                        self.bind_each(&e.vars, &items, i, span);""")
