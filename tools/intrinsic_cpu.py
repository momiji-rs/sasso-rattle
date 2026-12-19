"""Cross-check busy-host wall timings against per-process CPU time on Linux."""
import json
import os
import resource
from statistics import median
import subprocess
from time import perf_counter_ns

from intrinsic_bench import BIN, BUILD, PREVIOUS, STOCK, arguments, compare
from positions_bench import INDEX, inputs


def cpu_us():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round((r.ru_utime + r.ru_stime) * 1e6)


def sample(args):
    paths = inputs()
    engines = {"stock": (STOCK, "compile"), "previous": (PREVIOUS, "reuse"),
               "all": (BIN, "all"), "index": (INDEX, "index")}
    sample_cpu(args, paths, engines, ("bootstrap", "bulma", "changing_key", "rotate"), "intrinsic")


def sample_cpu(args, paths, engines, cases, prefix):
    os.sched_setaffinity(0, {args.cpu})
    rows = {}
    for name in cases:
        path = paths[name]
        row = {key: {"cpu_us": [], "elapsed_us": []} for key in engines}
        expected = None
        for i in range(2 * args.rounds):
            for key in reversed(engines) if i % 2 else engines:
                # The driver compiles once for verification and once in the
                # timed loop. Account for the entire child, including setup.
                before = cpu_us()
                start = perf_counter_ns()
                p = subprocess.run([*engines[key], path, "1"], capture_output=True, check=True)
                elapsed = (perf_counter_ns() - start) / 1000
                cpu = cpu_us() - before
                if expected is None:
                    expected = p.stdout
                compare(path, key, expected, p.stdout)
                row[key]["cpu_us"].append(cpu)
                row[key]["elapsed_us"].append(elapsed)
        rows[name] = row
        print(name, {k: round(median(v["cpu_us"])) for k, v in row.items()}, flush=True)
    (BUILD / f"{prefix}-cpu-{args.cpu}.json").write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    sample(arguments())
