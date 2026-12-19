"""Test a direct unitless path against the same compact Value layout."""
import shutil
from builtin_source import BUILD, ROOT, counters, replace

if __name__ == "__main__":
    dest = BUILD / "value-numeric-src"
    shutil.copytree(BUILD / "value-small-src", dest, dirs_exist_ok=True)
    shutil.copyfile(ROOT / "values/numeric.rs", dest / "eval/numeric.rs")
    replace(dest, "eval/mod.rs", "mod binop;", "mod binop;\nmod numeric;")
    anchor = "Expr::Binary { op, lhs, rhs, pos } => {\n                // `and`"
    replace(dest, "eval/expr.rs", anchor, """Expr::Binary { op, lhs, rhs, pos } => {
                if let Some(value) = self.quick_binary(*op, lhs, rhs) {
                    return Ok(value);
                }
                // `and`""")
    counters(dest, "counts.rs")
