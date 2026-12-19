"""Compare instructions with stock sasso and the experiment 14 executable."""
import json
import os

from output_process import BUILD, ENGINES, arguments, compare, inputs, run
from runtime import instructions

if __name__ == "__main__":
    args = arguments()
    os.sched_setaffinity(0, {args.cpu})
    paths = inputs()
    rows = {}
    for name in ("bootstrap", "bulma", "fontawesome", "large", "batch", "extend_heavy"):
        path = paths[name]
        css, log = run(BUILD / "function-run", path, "leaf")
        row = {}
        for key, command in ENGINES.items():
            out, diagnostics = run(command[0], path, command[1])
            compare(path, key, css, out)
            compare(path, key + " stderr", log, diagnostics)
            row[key] = instructions(command, path, 3, css)
        rows[name] = row
        print(name, {k: round((v / row["previous"] - 1) * 100, 3) for k, v in row.items()}, flush=True)
    (BUILD / "output-control.json").write_text(json.dumps(rows, indent=2) + "\n")
