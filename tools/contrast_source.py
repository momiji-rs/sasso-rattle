"""Test statement fusion independently and together with experiment 34."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "contrast-src"
shutil.copytree(BUILD / "shades-src", dest, dirs_exist_ok=True)
shutil.copy(ROOT / "contrast/plan.rs", dest / "eval/contrast.rs")
replace(dest, "framework.rs", "eval::shades::configure(&mode);", "eval::contrast::configure(&mode);")
replace(dest, "eval/mod.rs", "pub(crate) mod shades;",
        "pub(crate) mod shades; pub(crate) mod contrast;")
replace(dest, "eval/mod.rs", """                    for i in 0..control_flow::each_len(&items) {
                        self.bind_each(&e.vars, &items, i, span);
                        result = self.exec(&e.body, parents, sink);""",
        """                    let n = control_flow::each_len(&items);
                    let plan = contrast::Plan::prepare(self, &e.body, n);
                    for i in 0..n {
                        self.bind_each(&e.vars, &items, i, span);
                        result = match &plan {
                            Some(p) => p.run(self, parents, sink),
                            None => self.exec(&e.body, parents, sink),
                        };""")
for file, anchor, event in (
    ("eval/expr.rs", "fn eval_expr_inner(&mut self, expr: &Expr) -> Result<Value, Error> {", "expr"),
    ("eval/scope.rs", "fn push_scope(&mut self, semi_global: bool) {", "scope"),
    ("eval/mod.rs", "fn exec(&mut self, stmts: &[Stmt], parents: &[String], sink: &mut Sink<'_>) -> Result<(), Error> {", "exec"),
):
    replace(dest, file, anchor, anchor + f'\n        #[cfg(contrast_counts)] crate::probe("whole", "{event}", 0);')
