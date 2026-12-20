"""Evaluate truth-only conditions directly in the experiment 52 Joined evaluator."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "truth-src"
shutil.copytree(BUILD / "chains-src", dest, dirs_exist_ok=True)
for file in ("eval/mod.rs", "eval/control_flow.rs"):
    replace(dest, file, "self.eval_expr(c)?.is_truthy()", "self.eval_truth(c)?")
    replace(dest, file, """match self.eval_expr(cond) {
                            Ok(v) if v.is_truthy() => {}""",
            """match self.eval_truth(cond) {
                            Ok(true) => {}""")
for arg in ("&condition.value", "e", "expr"):
    replace(dest, "eval/control_flow.rs", f"self.eval_expr({arg})?.is_truthy()", f"self.eval_truth({arg})?")
replace(dest, "eval/utility.rs", "ev.eval_expr(r.condition)?.is_truthy()", "ev.eval_truth(r.condition)?")
file = "eval/expr.rs"
anchor = "            Expr::Unary { op, operand } => {"
replace(dest, file, anchor, """            Expr::Unary { op: UnOp::Not, operand } => {
                Ok(Value::Bool(!self.eval_truth(operand)?))
            }
""" + anchor)
replace(dest, file, "UnOp::Not => Ok(Value::Bool(!v.is_truthy())),", "UnOp::Not => unreachable!(),")
anchor = """                let l = self.eval_expr(lhs)?;
                match op {
                    BinOp::And => {"""
replace(dest, file, anchor, """                #[cfg(select_left)]
                if matches!(op, BinOp::And | BinOp::Or) {
                    if let Expr::Var { name, hint, .. } = &**lhs {
                        let and = matches!(op, BinOp::And);
                        if let Some(selected) = self.select_left(name, hint, and)? {
                            #[cfg(truth_counts)]
                            observe("value", *op, lhs, rhs, selected.is_none() == and);
                            return match selected {
                                Some(value) => Ok(value),
                                None => self.eval_expr(rhs),
                            };
                        }
                    }
                }
                let l = self.eval_expr(lhs)?;
                #[cfg(truth_counts)]
                observe("value", *op, lhs, rhs, l.is_truthy());
                match op {
                    BinOp::And => {""")
with (dest / file).open("a") as out:
    out.write("\n" + (ROOT / "truth/eval.rs").read_text())
(dest / "framework.rs").touch()
