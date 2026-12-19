"""Check the cost of the disabled specialization hook against experiment 13."""
import json
import os

from function_bench import BIN, BUILD, CASES, MODES, arguments, compare, fixtures, run
from runtime import instructions

if __name__ == "__main__":
    args = arguments()
    os.sched_setaffinity(0, {args.cpu})
    paths = fixtures()
    modes = {"previous": (BUILD / "aot-run", "native"), **{m: (BIN, m) for m in MODES}}
    rows = {}
    for name in CASES:
        path = paths[name]
        css, diagnostics = run(modes["previous"][0], path, "native")
        n = 3 if name in ("bootstrap", "bulma") else 100 if name.startswith("series") else 8
        row = {}
        for label, command in modes.items():
            actual, log = run(command[0], path, command[1])
            compare(path, label, css, actual)
            compare(path, label + " diagnostics", diagnostics, log)
            row[label] = instructions(command, path, n, css)
        rows[name] = row
        print(name, {k: round((v / row["previous"] - 1) * 100, 3) for k, v in row.items()}, flush=True)
    (BUILD / "function-control.json").write_text(json.dumps(rows, indent=2) + "\n")
