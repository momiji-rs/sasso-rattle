"""Count owned evaluations, clones and actual comparison outcomes outside timed runs."""
import shutil
import sys
from builtin_source import BUILD, ROOT, replace

mode = sys.argv[1]
base = {"joined": "chains", "group": "truth"}.get(mode, f"branch-{mode}")
dest = BUILD / f"branch-{mode}-probe-src"
shutil.copytree(BUILD / f"{base}-src", dest, dirs_exist_ok=True)
replace(dest, "value.rs", "#[derive(Debug, Clone, PartialEq)]\npub(crate) enum Value",
        "#[derive(Debug, PartialEq)]\npub(crate) enum Value")
with (dest / "value.rs").open("a") as out:
    out.write("\n" + (ROOT / "values/census.rs").read_text())
anchor = "pub(super) fn eval_expr(&mut self, expr: &Expr) -> Result<Value, Error> {"
replace(dest, "eval/expr.rs", anchor, anchor + '\n        crate::probe("calls", "owned", 0);')
(dest / "framework.rs").touch()
