"""Split direct binary truth tests by actual fast path outcome in an untimed Group build."""
import shutil
import sys
from builtin_source import replace
from truth_bench import BUILD, ROOT, STOCK, inputs, observation, run, save


def instrument():
    dest = BUILD / "truth-plans-src"
    shutil.copytree(BUILD / "truth-src", dest, dirs_exist_ok=True)
    replace(dest, "ast.rs", "pub(crate) enum BinOp {", "#[derive(Debug)]\npub(crate) enum BinOp {")
    file = "eval/expr.rs"
    # The marker applies only to the immediate operand. Recursive children
    # return to the normal entry point, even under nested calls.
    replace(dest, file, "match self.eval_expr_inner(expr)", "match self.eval_expr_inner(expr, false)")
    replace(dest, file, "fn eval_expr_inner(&mut self, expr: &Expr)",
            "fn eval_expr_inner(&mut self, expr: &Expr, testing: bool)")
    replace(dest, file, "Ok(self.eval_expr(expr)?.is_truthy())", """if matches!(expr, Expr::Binary { .. }) {
            return self.eval_expr_inner(expr, true)
                .map(|v| v.is_truthy()).map_err(|e| self.finalize_error(e));
        }
        Ok(self.eval_expr(expr)?.is_truthy())""")
    replace(dest, file, "if let Some(value) = self.execute_plan(*plan, *op, lhs, rhs) {", """
                let result = self.execute_plan(*plan, *op, lhs, rhs);
                if testing {
                    crate::probe(if result.is_some() { "plan" } else { "general" },
                        &format!("{:?}:{}:{}", op, shape(lhs), shape(rhs)), 0);
                }
                if let Some(value) = result {""")
    shapes = (ROOT / "reads/probe.rs").read_text()
    with (dest / file).open("a") as out:
        out.write("\n" + shapes[shapes.index("pub(crate) fn shape("):])
    (dest / "framework.rs").touch()


def check():
    results = {}
    for name, path in inputs().items():
        if name not in ("bootstrap", "bulma", "fontawesome"):
            continue
        results[name] = {}
        for suffix, style in (("", "expanded"), ("-c", "compressed")):
            ref = run(STOCK, path, "compile" + suffix)
            row = results[name][style] = {"general": {}, "plan": {}}
            for line in observation(BUILD / "truth-plans", path, "stream" + suffix, ref, b"probe "):
                _, n, key = line.decode().split()
                group, shape = key.removesuffix("/0").split(".", 1)
                row[group][shape] = int(n)
            print(name, style, {k: sum(v.values()) for k, v in row.items()})
    save("plans", results)


if __name__ == "__main__":
    if sys.argv[1:] == ["--instrument"]:
        instrument()
    else:
        check()
