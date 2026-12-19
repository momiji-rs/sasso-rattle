"""One fresh process per compile. Sample Linux peak RSS in separate processes."""
import json
import os
from pathlib import Path
from select import select
from statistics import median
import subprocess as sp
from time import perf_counter_ns

from output_bench import BIN, BUILD, arguments, compare, inputs, run

ENGINES = {"stock": (BUILD / "framework-stock", "compile"),
           "previous": (BUILD / "function-run", "leaf"),
           **{m: (BIN, m) for m in ("base", "pair", "all")}}


def peak(command, path, expected):
    # Read VmHWM when the completed output is blocked on a small pipe.
    if len(expected) <= 4096:
        raise ValueError("Expected more than one pipe of output")
    with sp.Popen([*command, path, "0"], stderr=sp.DEVNULL, stdout=sp.PIPE, pipesize=4096) as proc:
        try:
            if not select([proc.stdout], [], [], 30)[0] or proc.poll() is not None:
                raise RuntimeError("Driver failed to reach the output barrier")
            status = Path(f"/proc/{proc.pid}/status").read_text()
            line = next(s for s in status.splitlines() if s.startswith("VmHWM:"))
        finally:
            data, _ = proc.communicate()
    if proc.returncode or line.split()[2] != "kB":
        raise RuntimeError("Unexpected peak RSS record")
    compare(path, "peak", expected, data.split(b"\n", 1)[1])
    return int(line.split()[1])


def measure_processes(args, paths, engines, cases, prefix):
    os.sched_setaffinity(0, {args.cpu})
    rows = {}
    for name in cases:
        path = paths[name]
        css, log = run(engines["base"][0], path, engines["base"][1])
        row = {key: {"us": [], "peak_kib": []} for key in engines}
        for key, (binary, mode) in engines.items():
            out, diag = run(binary, path, mode)
            compare(path, key, css, out)
            compare(path, key + " stderr", log, diag)
        for i in range(2 * args.rounds):
            for key in reversed(engines) if i % 2 else engines:
                start = perf_counter_ns()
                sp.run([*engines[key], path, "0"], stdout=sp.DEVNULL, stderr=sp.DEVNULL, check=True)
                row[key]["us"].append((perf_counter_ns() - start) / 1000)
        for i in range(3 if len(css) > 4096 else 0):
            for key in reversed(engines) if i % 2 else engines:
                row[key]["peak_kib"].append(peak(engines[key], path, css))
        rows[name] = row
        print(name, {k: [round(median(x)) if x else None for x in v.values()] for k, v in row.items()}, flush=True)
    (BUILD / f"{prefix}-process-{args.cpu}.json").write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    measure_processes(arguments(), inputs(), ENGINES,
                      ("bootstrap", "bulma", "fontawesome", "large", "batch"), "output")
