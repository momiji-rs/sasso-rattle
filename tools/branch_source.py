"""Build independent literal, comparison, branch and combined experiments."""
import shutil
import sys

from builtin_source import BUILD, ROOT, replace

mode = sys.argv[1]
assert mode in ("literal", "direct", "jump", "both")
dest = BUILD / f"branch-{mode}-src"
base = "chains" if mode == "literal" else "truth"
shutil.copytree(BUILD / f"{base}-src", dest, dirs_exist_ok=True)

if mode in ("literal", "both"):
    # Restrict the new classifier to variable equality. Other text consumers
    # include calls with different ownership and shadowing rules.
    anchor = "                    || text(rhs).is_some() =>"
    replace(dest, "plan.rs", anchor, """                    || text(rhs).is_some()
                    || matches!(rhs, Expr::QuotedString(Template::Parts(p)) if p.is_empty()) =>""")
    anchor = "            Expr::Null => Some(matches!(v, Value::Null)),"
    replace(dest, "eval/fusion.rs", anchor, anchor + """
            Expr::QuotedString(Template::Parts(p)) if p.is_empty() => {
                #[cfg(branch_counts)]
                crate::probe("branch", "empty", 0);
                Some(matches!(v, Value::Str(s) if s.text.is_empty()))
            }""")

if mode != "literal":
    # Share the existing leaf, type, map and channel guards with execute_plan.
    file = "eval/fusion.rs"
    src = (dest / file).read_text()
    begin = src.index("        let flags = ENABLED.get();", src.index("pub(super) fn execute_plan("))
    end = src.index("        Some(Value::Bool(equal ^ matches!(op, BinOp::Neq)))", begin)
    body = src[begin:end].replace("return Some(Value::Bool(match op {", "return Some(match op {")
    body = body.replace("                }));", "                });")
    product = "            Plan::Product if flags & PRODUCT != 0 => return self.product_get(lhs, rhs),\n"
    assert product in body
    body = body.replace(product, "")
    (dest / file).write_text(src[:begin] + """        if plan == Plan::Product {
            if ENABLED.get() & PRODUCT == 0 || self.options.source_map || self.in_plain_css
                || self.in_supports_declaration { return None; }
            return self.product_get(lhs, rhs);
        }
        self.boolean_plan(plan, op, lhs, rhs).map(Value::Bool)
    }
    #[inline]
    pub(super) fn boolean_plan(&mut self, plan: crate::plan::Plan, op: BinOp,
                               lhs: &Expr, rhs: &Expr) -> Option<bool> {
        use crate::plan::Plan;
""" + body + """        Some(equal ^ matches!(op, BinOp::Neq))
    }
}
""")
    file = "eval/numeric.rs"
    replace(dest, file, "fn read_number(", "pub(super) fn read_number<T>(")
    replace(dest, file, "use_number: impl Fn(&Number) -> Option<Value>,\n    ) -> Option<Value>",
            "use_number: impl Fn(&Number) -> Option<T>,\n    ) -> Option<T>")
    file = "eval/expr.rs"
    anchor = "        Ok(self.eval_expr(expr)?.is_truthy())"
    replace(dest, file, anchor, """        if let Expr::Binary { plan, op, lhs, rhs, pos } = expr {
            if matches!(op, BinOp::Eq | BinOp::Neq | BinOp::Gt | BinOp::Lt | BinOp::Ge | BinOp::Le) {
                crate::stack::check().map_err(|e| self.finalize_error(e))?;
                return self.compare_truth(*plan, *op, lhs, rhs, *pos);
            }
        }
""" + anchor)
    if mode in ("jump", "both"):
        src = (dest / file).read_text()
        start = src.index("    pub(super) fn eval_truth(")
        first = src.index("            Expr::Var { name, hint, .. } =>", start)
        logic = src.index("            Expr::Binary {", first)
        end = src.index("            _ => {}", logic)
        (dest / file).write_text(src[:start] + """    #[inline(always)]
    fn test_atom(&mut self, expr: &Expr) -> Result<bool, Error> {
        match expr {
""" + src[first:logic] + src[end:] + "\n" + (ROOT / "branch/jump.rs").read_text())
    with (dest / file).open("a") as out:
        out.write("\n" + (ROOT / "branch/compare.rs").read_text())

(dest / "framework.rs").touch()
