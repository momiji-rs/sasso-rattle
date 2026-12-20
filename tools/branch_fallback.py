"""Record the actual operands reaching the remaining general comparisons."""
import shutil
import sys

from branch_bench import BUILD, ROOT, STOCK, inputs, observation, run, save
from builtin_source import replace


def instrument():
    dest = BUILD / "branch-fallback-src"
    shutil.copytree(BUILD / "branch-both-src", dest, dirs_exist_ok=True)
    replace(dest, "ast.rs", "pub(crate) enum BinOp {", "#[derive(Debug)]\npub(crate) enum BinOp {")
    anchor = "        let r = self.eval_expr(rhs)?;\n        eval_binary(op, l.without_slash(), r.without_slash(), pos)"
    replace(dest, "eval/expr.rs", anchor, anchor.replace("        eval_binary", """        observe_fallback(op, lhs, rhs, &l, &r);
        eval_binary"""))
    with (dest / "eval/expr.rs").open("a") as out:
        out.write("\n" + (ROOT / "branch/fallback.rs").read_text())
    (dest / "framework.rs").touch()


def check():
    results = {}
    paths = inputs()
    for name in ("bootstrap", "bulma", "fontawesome"):
        path = paths[name]
        results[name] = {}
        for suffix, style in (("", "expanded"), ("-c", "compressed")):
            ref = run(STOCK, path, "compile" + suffix)
            row = results[name][style] = {}
            for line in observation(BUILD / "branch-fallback", path, "stream" + suffix, ref, b"probe "):
                _, n, key = line.decode().split()
                assert key.startswith("fallback.") and key.endswith("/0")
                row[key[9:-2]] = int(n)
            print(name, style, sum(row.values()))
    save("fallback", results)


if __name__ == "__main__":
    if sys.argv[1:] == ["--instrument"]:
        instrument()
    else:
        check()
