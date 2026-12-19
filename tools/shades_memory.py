"""Measure the Linux high-water mark of a single fresh compile."""
import json
import os
from statistics import median

from output_process import peak
from shades_bench import BIN, BUILD, MODES, OLD, arguments, inputs, run


def collect(args):
    os.sched_setaffinity(0, {args.cpu})
    paths = inputs()
    commands = {"previous": (OLD, "bounded"), **{mode: (BIN, mode) for mode in MODES}}
    rows = {}
    for name in ("bootstrap", "bulma", "shades_rotate", "shades_limit"):
        path = paths[name]
        css, _ = run(OLD, path, "bounded")
        row = {key: [] for key in commands}
        for i in range(args.rounds):
            for key in reversed(commands) if i % 2 else commands:
                row[key].append(peak(commands[key], path, css))
        rows[name] = row
        print(name, {k: median(v) for k, v in row.items()}, flush=True)
    data = dict(cpu=args.cpu, rounds=args.rounds, peak_kib=rows)
    (BUILD / "shades-memory.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    collect(arguments())
