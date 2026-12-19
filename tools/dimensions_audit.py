"""Count expression visits, variable reads and number copies in untimed builds."""
import shutil
import sys
from builtin_source import BUILD, ROOT, replace

name = sys.argv[1]
dest = BUILD / f"dimensions-{name}-audit-src"
shutil.copytree(BUILD / f"{name}-src", dest, dirs_exist_ok=True)
for file, anchor, label in (
    ("expr.rs", "fn eval_expr_inner(&mut self, expr: &Expr) -> Result<Value, Error> {", "eval"),
    ("slots.rs", "read: impl Fn(&Value) -> T,\n    ) -> Option<T> {", "read"),
    ("binop.rs", "fn coerce_pair(a: &Number, b: &Number, pos: Pos) -> Result<(f64, f64, Number), Error> {",
     "coerce"),
):
    replace(dest, "eval/" + file, anchor, anchor + f'\n        crate::probe("calls","{label}",0);')
replace(dest, "value.rs", "#[derive(Debug, Clone, PartialEq)]\npub(crate) enum Value",
        "#[derive(Debug, PartialEq)]\npub(crate) enum Value")
with (dest / "value.rs").open("a") as f:
    f.write((ROOT / "values/census.rs").read_text())
(dest / "framework.rs").touch()
