"""Add per-invocation prefix reuse to experiment 30's statement interpreter."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "licm-src"
shutil.copytree(BUILD / "pathmemo-src", dest, dirs_exist_ok=True)
shutil.copy(ROOT / "licm/plan.rs", dest / "eval/licm.rs")
replace(dest, "framework.rs", "eval::pathmemo::configure(&mode);",
        'eval::pathmemo::configure("bounded"); eval::licm::configure(&mode);')
replace(dest, "eval/mod.rs", "pub(crate) mod pathmemo;",
        "pub(crate) mod pathmemo; pub(crate) mod licm;")
replace(dest, "eval/mod.rs", """                    for i in 0..control_flow::each_len(&items) {
                        self.bind_each(&e.vars, &items, i, span);
                        result = self.exec(&e.body, parents, sink);""",
        """                    let n = control_flow::each_len(&items);
                    let mut plan = licm::Plan::prepare(self, e, n);
                    for i in 0..n {
                        self.bind_each(&e.vars, &items, i, span);
                        let mut start = 0;
                        if let Some(p) = &mut plan {
                            if i == 0 {
                                result = self.exec(&e.body[..p.len], parents, sink);
                                if result.is_err() { break; }
                                p.capture(self);
                                start = p.len;
                            } else if p.replay(self) {
                                start = p.len;
                            } else {
                                plan = None;
                            }
                        }
                        result = self.exec(&e.body[start..], parents, sink);""")
anchor = "fn eval_expr_inner(&mut self, expr: &Expr) -> Result<Value, Error> {"
replace(dest, "eval/expr.rs", anchor, anchor + """
        #[cfg(licm_counts)] {
            crate::probe("expr", "all", 0);
            if let Expr::Func(c) = expr {
                if matches!(c.name.as_str(), "map-get" | "if") {
                    crate::probe("expr", &c.name, 0);
                }
            }
        }""")
