"""Count owned expression visits and cache events outside the timing builds."""
import shutil
from builtin_source import BUILD, replace

dest = BUILD / "adaptive-probe-src"
shutil.copytree(BUILD / "adaptive-src", dest, dirs_exist_ok=True)
anchor = "pub(super) fn eval_expr(&mut self, expr: &Expr) -> Result<Value, Error> {"
replace(dest, "eval/expr.rs", anchor, anchor + '\n        crate::probe("calls", "owned", 0);')
(dest / "framework.rs").touch()
