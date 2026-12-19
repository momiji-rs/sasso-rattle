"""Measure fresh processes and compare against two independent executables."""
import json
import os

from extend_bench import BIN, BUILD, STOCK, arguments, compare, inputs, run
from output_process import measure_processes
from runtime import instructions

ENGINES = {"stock": (STOCK, "compile"), "previous": (BUILD / "output-run", "pair"),
           **{mode: (BIN, mode) for mode in ("base", "index", "share", "both")}}
CASES = ("bootstrap", "bulma", "fontawesome", "extend_heavy", "sparse_512",
         "sparse_4096", "late_512", "repeated", "matrix")


if __name__ == "__main__":
    args = arguments()
    paths = inputs()
    measure_processes(args, paths, ENGINES, CASES, "extend")
    if os.getenv("RUNTIME_PERF") == "1":
        rows = {}
        for name in CASES:
            path = paths[name]
            css, log = run(BIN, path, "base")
            row = {}
            for key, command in ENGINES.items():
                out, diagnostics = run(command[0], path, command[1])
                compare(path, key, css, out)
                compare(path, key + " stderr", log, diagnostics)
                row[key] = instructions(command, path, 3, css)
            rows[name] = row
            print(name, {k: round((v / row["previous"] - 1) * 100, 3) for k, v in row.items()}, flush=True)
        (BUILD / f"extend-control-{args.cpu}.json").write_text(json.dumps(rows, indent=2) + "\n")
