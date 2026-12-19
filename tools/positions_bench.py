"""Measure ordered key search with and without a shared string index."""
import json
import os

from intrinsic_bench import BIN, PREVIOUS, STOCK, arguments, check, compare, measure, probes, run, timed
from intrinsic_cases import BUILD, inputs as earlier
from output_process import measure_processes

INDEX = BUILD / "positions-run"
CASES = ("bootstrap", "bulma", "first", "last", "changing_key", "rotate", "early", "mutating")


def inputs():
    paths = earlier()
    paths["early"] = BUILD / "position-early.scss"
    paths["early"].write_text(paths["first"].read_text().replace(
        "list.index(map.keys($table), $key)", "map.get($table, $key)"))
    paths["mutating"] = BUILD / "position-mutating.scss"
    table = ", ".join(f"k{i}: {i}" for i in range(64))
    paths["mutating"].write_text(f"""@use "sass:map";
@use "sass:list";
$table: ({table}, 1in: 2, "tail": null);
$sum: 0;
@for $i from 1 through 1024 {{
  @if $i % 64 == 1 {{
    $table: map.remove($table, k0);
    $table: map.set($table, k0, $i);
  }}
  $key: "k0";
  $sum: $sum + list.index(map.keys($table), $key) + map.get($table, $key);
  @if map.has-key($table, tail) and not map.has-key($table, missing) {{
    $sum: $sum + map.get($table, 96px);
  }}
}}
.summary {{ value: $sum; }}
""")
    return paths


def verify(paths):
    check(paths)
    rows = {}
    for name, path in paths.items():
        for suffix in ("", "-c"):
            css, log = run(STOCK, path, "compile" + suffix)
            for mode in ("scan", "index"):
                out, stderr = run(INDEX, path, mode + suffix)
                compare(path, mode, css, out)
                compare(path, mode + " stderr", log, stderr)
            if not suffix:
                rows[name] = probes(path, INDEX, "audit-index", css)
                if name in CASES:
                    print(name, rows[name], flush=True)
    for n in ("first", "early"):
        assert rows[n]["position.scan/0"] == 1024 and "position.build/0" not in rows[n]
    assert rows["last"]["position.indexed/0"] == 1021
    assert rows["changing_key"]["position.build/0"] == 1
    assert rows["rotate"]["position.build/0"] == 1
    assert rows["mutating"]["position.build/0"] == 16
    (BUILD / "positions-counts.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(f"Checked {len(paths)} inputs in two styles and both position modes.")


def comparisons(confirm):
    for name in reversed(CASES) if confirm else CASES:
        yield "index", name, (INDEX, "scan"), (INDEX, "index")
        yield "vs_intrinsic", name, (BIN, "all"), (INDEX, "index")
        yield "vs_recipe", name, (PREVIOUS, "reuse"), (INDEX, "index")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        confirm = os.getenv("INTRINSIC_CONFIRM") == "1"
        filename = "positions-confirm.json" if confirm else "positions.json"
        measure(args, paths, comparisons(confirm), filename, timed)
    elif os.getenv("INTRINSIC_PROCESS") == "1":
        engines = {"stock": (STOCK, "compile"), "previous": (PREVIOUS, "reuse"),
                   "base": (BIN, "all"), "scan": (INDEX, "scan"), "index": (INDEX, "index")}
        measure_processes(args, paths, engines, CASES, "positions")
    else:
        verify(paths)
