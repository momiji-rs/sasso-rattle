"""Derive three same-unit arithmetic variants from the direct dispatch driver."""
import shutil

from builtin_source import BUILD, ROOT, replace

dest = BUILD / "dimensions-src"
shutil.copytree(BUILD / "dispatch-src", dest, dirs_exist_ok=True)
replace(dest, "eval/fusion.rs", "return self.quick_binary(op, lhs, rhs);",
        "return self.dimensional_binary(op, lhs, rhs);")
anchor = "let b = self.unitless_leaf(right)?;"
replace(dest, "eval/numeric.rs", anchor, anchor + """
        Self::unitless_result(op, a, b)
    }

    #[inline]
    fn unitless_result(op: BinOp, a: f64, b: f64) -> Option<Value> {
        use BinOp::*;""")
with (dest / "eval/numeric.rs").open("a") as f:
    f.write((ROOT / "dimensions/numbers.rs").read_text())
anchor = "Add | Sub | Mul | Mod | Lt | Le | Gt | Ge if numeric(rhs) && numeric(lhs) => Numeric,"
replace(dest, "plan.rs", anchor, anchor + """
        Add | Sub | Lt | Le | Gt | Ge
            if cfg!(wide) && matches!(lhs, Expr::Var { .. } | Expr::Number(..))
                && matches!(rhs, Expr::Var { .. } | Expr::Number(..)) => Numeric,""")
(dest / "framework.rs").touch()
