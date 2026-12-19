"""Revisit experiment 21's six full compiles using matched release flags."""
import json
import os
from statistics import median
import subprocess as sp

from audit_inputs import CASES, CLEAN, inputs, run
from audit_time import PIN, arguments, batch
from dimensions_bench import BUILD, ENGINES, OLD

COMMANDS = {"stock": CLEAN["stock"], "dispatch": (OLD, "all"), "single": (ENGINES["single"], "all")}


def ratios(row, old, new):
    def sample(name, metric):
        return median(x[metric] for x in row[name]["samples"])
    return [sample(old, k) / sample(new, k) for k in ("cycles", "instructions", "us")]


def measure(args):
    os.sched_setaffinity(0, {args.cpu})
    confirm = os.getenv("DIMENSIONS_CONFIRM") == "1"
    paths, rows = inputs(), {}
    for name in reversed(CASES) if confirm else CASES:
        path = paths[name]
        css, _ = run(COMMANDS["stock"][0], path, "compile")
        row = {}
        for key, cmd in COMMANDS.items():
            trial = batch(cmd, path, 2, css)
            count = max(2, min(512, round(200_000_000 / trial["cycles"])))
            row[key] = dict(iterations=count, samples=[])
        for i in range(2 * args.rounds):
            for key in reversed(COMMANDS) if (i + int(confirm)) % 2 else COMMANDS:
                r = row[key]
                r["samples"].append(batch(COMMANDS[key], path, r["iterations"], css))
        rows[name] = row
        print(name, "stock/single", *(round(x, 3) for x in ratios(row, "stock", "single")), flush=True)
    result = dict(pin=PIN, rustc=sp.check_output([os.getenv("RUSTC", "rustc"), "-V"], text=True).strip(),
                  cpu=args.cpu, rounds=args.rounds, cases=rows)
    suffix = "-confirm" if confirm else ""
    (BUILD / f"dimensions-total{suffix}.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    measure(arguments())
