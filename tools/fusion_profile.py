"""Record operator and call shapes as visited by the experiment 23 interpreter."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "fusion-profile-src"
shutil.copytree(BUILD / "early-src", dest, dirs_exist_ok=True)
shutil.copyfile(ROOT / "fusion/profile.rs", dest / "eval/shapes.rs")
replace(dest, "eval/mod.rs", "mod expr;", "mod expr; mod shapes;")
anchor = "pub(super) fn eval_expr_inner(&mut self, expr: &Expr) -> Result<Value, Error> {"
replace(dest, "eval/expr.rs", anchor, anchor + "\n        super::shapes::observe(expr);")
(dest / "framework.rs").touch()
