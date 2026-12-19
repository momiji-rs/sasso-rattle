"""Specialize the positional loop and vary where the leaf evaluator runs."""
import shutil

from builtin_source import BUILD, ROOT, replace

dest = BUILD / "arguments-src"
shutil.copytree(BUILD / "segments-src", dest, dirs_exist_ok=True)
control = "eval/control_flow.rs"
anchor = "        explicit_pos.reserve_exact(args.len());"
replace(dest, control, anchor, (ROOT / "arguments/positional.rs.in").read_text() + anchor)
replace(dest, control, "let v = self.eval_expr(&a.value)?;", 'let v = self.argument_value(&a.value, "general")?;')
for value in ("&arg.value", "value"):
    replace(dest, "eval/meta.rs", f"self.eval_expr({value})?.without_slash()",
            f'self.argument_value({value}, "module")?.without_slash()')
expr = "eval/expr.rs"
anchor = "        match self.eval_expr_inner(expr) {"
replace(dest, expr, anchor, """        #[cfg(all_leaves)]
        if let Some(v) = self.resolved_leaf(expr) {
            crate::stack::check().map_err(|e| self.finalize_error(e))?;
            #[cfg(argument_counts)]
            crate::probe("expr", "leaf", 0);
            return Ok(v);
        }
        #[cfg(argument_counts)]
        crate::probe("expr", "full", 0);
""" + anchor)
with (dest / expr).open("a") as out:
    out.write("\n" + (ROOT / "arguments/leaves.rs").read_text())
(dest / "framework.rs").touch()
