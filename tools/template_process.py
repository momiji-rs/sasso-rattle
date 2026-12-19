"""Measure a brand new process per compile, including startup and entry I/O."""
import json
import os
from statistics import median
import subprocess as sp
import time

from builtin_memory import peak
from template_bench import BUILD, ENGINES, HYBRID, STOCK, arguments, fixtures, run


def once(binary, path):
    # Zero iterations emits one length-prefixed compilation, without any
    # warm-up. Direct output to the same sink for every process.
    start = time.perf_counter_ns()
    sp.run([binary, "compile", path, "0"], stdout=sp.DEVNULL, stderr=sp.DEVNULL, check=True)
    return (time.perf_counter_ns() - start) / 1e6


def measure_processes(args, paths, engines, prefix):
    os.sched_setaffinity(0, {args.cpu})
    report = {"cpu": args.cpu, "rounds": args.rounds, "cases": {}}
    for name in ("bulma", "bootstrap", "fontawesome"):
        path = paths[name]
        reference = run(STOCK, path, "compile")[0]
        rows = {label: {"ms": [], "peak_kib": []} for label in engines}
        for i in range(2 * args.rounds):
            for label in reversed(engines) if i % 2 else engines:
                rows[label]["ms"].append(once(engines[label], path))
        for i in range(3):
            for label in reversed(engines) if i % 2 else engines:
                rows[label]["peak_kib"].append(peak(engines[label], path, reference))
        report["cases"][name] = rows
        for label, samples in rows.items():
            print(name, label, round(median(samples["ms"]), 2), "ms",
                  median(samples["peak_kib"]), "KiB", flush=True)
    (BUILD / f"{prefix}-process-{args.cpu}.json").write_text(json.dumps(report, indent=2) + "\n")

if __name__ == "__main__":
    args = arguments()
    engines = {"stock": STOCK, "hybrid": HYBRID, "plan": ENGINES["plan"], "combined": ENGINES["combined"]}
    measure_processes(args, fixtures(), engines, "template")
