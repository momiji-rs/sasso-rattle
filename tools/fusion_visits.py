"""Count actual interpreter entries with fusion off and on in the same build."""
from argparse import ArgumentParser
import json
import shutil

from builtin_source import replace
from fusion_bench import BUILD, OLD, inputs, probes, run

BINARY = BUILD / "fusion-visits"


def instrument():
    dest = BUILD / "fusion-visits-src"
    shutil.copytree(BUILD / "fusion-src", dest, dirs_exist_ok=True)
    anchor = "pub(super) fn eval_expr_inner(&mut self, expr: &Expr) -> Result<Value, Error> {"
    replace(dest, "eval/expr.rs", anchor, anchor + '\n        crate::probe("visit","eval",0);')
    (dest / "framework.rs").touch()


def check():
    paths = inputs()
    shapes = json.loads((BUILD / "fusion-shapes.json").read_text())
    counts = json.loads((BUILD / "fusion-counts.json").read_text())
    rows = {}
    for name, shape in shapes.items():
        css, _ = run(OLD, paths[name], "forward")
        row = {}
        for mode in ("base", "all"):
            data = probes(paths[name], BINARY, "audit-" + mode, css)
            row[mode] = data.pop("visit.eval/0")
            assert data == (counts[name] if mode == "all" else {})
        assert sum(shape.values()) == row["base"] >= row["all"]
        rows[name] = row
        print(name, row, flush=True)
    (BUILD / "fusion-visits.json").write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--instrument", action="store_true")
    if parser.parse_args().instrument:
        instrument()
    else:
        check()
