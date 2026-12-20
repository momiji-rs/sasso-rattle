"""Inspect string template equality in the experiment 53 Group observer."""
import json
import shutil
import sys

from builtin_source import replace
from truth_bench import BUILD, ROOT, STOCK, inputs, observation, run
from reads_report import read


def instrument():
    dest = BUILD / "branch-inspect-src"
    shutil.copytree(BUILD / "truth-plans-src", dest, dirs_exist_ok=True)
    anchor = "if testing {"
    replace(dest, "eval/expr.rs", anchor, anchor + "\n                    observe_template(*op, lhs, rhs);")
    with (dest / "eval/expr.rs").open("a") as out:
        out.write("\n" + (ROOT / "branch/inspect.rs").read_text())
    (dest / "framework.rs").touch()


def check():
    results = {}
    baseline = read(ROOT / "results/truth/truth-plans.json")
    for name, styles in baseline.items():
        path = inputs()[name]
        results[name] = {}
        for suffix, style in (("", "expanded"), ("-c", "compressed")):
            ref = run(STOCK, path, "compile" + suffix)
            row = {"general": {}, "plan": {}, "template": {}}
            for line in observation(BUILD / "branch-inspect", path, "stream" + suffix, ref, b"probe "):
                _, n, key = line.decode().split()
                group, shape = key.removesuffix("/0").split(".", 1)
                row[group][shape] = int(n)
            results[name][style] = row.pop("template")
            assert row == styles[style]
            print(name, style, results[name][style])
    (BUILD / "branch-inspect.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    if sys.argv[1:] == ["--instrument"]:
        instrument()
    else:
        check()
