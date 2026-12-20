"""Attribute logical operator choices without evaluating skipped operands."""
import sys
from builtin_source import BUILD, ROOT, replace
from reads_phases import instrument

source = sys.argv[1]
label = "truth-joined" if source == "chains" else "truth"
instrument(source, label)
dest = BUILD / f"{label}-phase-src"
file = "eval/expr.rs"
if source == "chains":
    helpers = (ROOT / "truth/eval.rs").read_text()
    with (dest / file).open("a") as out:
        out.write("\n" + helpers[helpers.index("fn shape("):])
    anchor = """                let l = self.eval_expr(lhs)?;
                match op {
                    BinOp::And => {"""
    replace(dest, file, anchor, anchor.replace("match op", 'observe("value", *op, lhs, rhs, l.is_truthy());\n                match op'))
anchor = "pub(super) fn eval_expr(&mut self, expr: &Expr) -> Result<Value, Error> {"
replace(dest, file, anchor, anchor + '\n        crate::probe("owned", shape(expr), 0);')
(dest / "framework.rs").touch()
