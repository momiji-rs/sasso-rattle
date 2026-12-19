"""Extend experiment 33's prefix recognizer in the experiment 42 evaluator."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "utility-src"
shutil.copytree(BUILD / "splice-src", dest, dirs_exist_ok=True)
source = (ROOT / "licm/plan.rs").read_text()
source = source[:source.index("use std::cell::Cell;")] + source[source.index("pub(super) struct Plan"):]
source = source.replace("LIMIT.get()", "8").replace("licm_counts", "utility_counts")
start = source.index("        if self.version !=")
end = source.index("            #[cfg(utility_counts)]", start)
source = source[:start] + "        if !self.valid(ev) {\n" + source[end:]
(dest / "eval/utility.rs").write_text(source + "\n" + (ROOT / "utility/plan.rs").read_text())
replace(dest, "eval/mod.rs", "pub(crate) mod tailguard;", "pub(crate) mod tailguard; mod utility;")
anchor = "                    for i in start..n {"
replace(dest, "eval/mod.rs", anchor, """                    if !cfg!(utility_off) && n >= 2 && e.body.len() > 1 && plan.is_none() {
                        if let Some(p) = utility::Plan::prepare(self, e, n) {
                            result = p.run(self, e, &items, span, parents, sink);
                            start = n;
                        }
                    }
""" + anchor)
anchor = "fn eval_expr_inner(&mut self, expr: &Expr) -> Result<Value, Error> {"
replace(dest, "eval/expr.rs", anchor, anchor + """
        #[cfg(utility_counts)] {
            crate::probe("expr", "all", 0);
            if let Expr::Func(c) = expr {
                if matches!(c.name.as_str(), "map-get" | "if" | "map-has-key" | "str-slice") {
                    crate::probe("expr", &c.name, 0);
                }
            }
        }""")
(dest / "framework.rs").touch()
