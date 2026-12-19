"""Vary only the data representation on top of experiment 11's template build."""
import shutil
import subprocess as sp
import sys

from builtin_source import BUILD, ROOT, counters, replace


def prepare(name):
    dest = BUILD / f"value-{name}-src"
    shutil.copytree(BUILD / "template-plan-src", dest, dirs_exist_ok=True)
    if name == "counts":
        replace(dest, "value.rs", "#[derive(Debug, Clone, PartialEq)]\npub(crate) enum Value",
                "#[derive(Debug, PartialEq)]\npub(crate) enum Value")
        with (dest / "value.rs").open("a") as f:
            f.write("\n" + (ROOT / "values/census.rs").read_text())
        replace(dest, "eval/expr.rs", "match self.eval_expr_inner(expr) {\n            Ok(v) => Ok(v),",
                """match self.eval_expr_inner(expr) {
            Ok(v) => { crate::probe("expression", v.type_name(), 0); Ok(v) },""")
        counters(dest, "counts.rs")
    for patch in {"wide": ["color"], "middle": ["color", "slash"],
                  "small": ["color", "slash", "rare"]}.get(name, []):
        sp.run(["patch", "-s", "-p1", "-i", ROOT / "values" / (patch + ".patch")],
               cwd=dest, check=True)
    lib = (dest / "lib.rs").read_text()
    (dest / "size.rs").write_text(lib + (ROOT / "values/size.rs").read_text())
    (dest / "framework.rs").write_text(lib + (ROOT / "runtime/framework.rs").read_text())


if __name__ == "__main__":
    prepare(sys.argv[1])
