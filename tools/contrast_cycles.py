"""Collect paired wall, cycles and instructions under the same load."""
import json
import os
import subprocess as sp

from audit_time import PIN, arguments, batch
from contrast_bench import BIN, BUILD, MODES, OLD, inputs, run


def collect(args):
    os.sched_setaffinity(0, {args.cpu})
    paths = inputs()
    reverse = os.getenv("CONTRAST_CONFIRM") == "1"
    commands = {"previous": (OLD, "bounded"), **{mode: (BIN, mode) for mode in MODES}}
    rows = {}
    names = ("bootstrap", "bulma")
    for name in reversed(names) if reverse else names:
        path = paths[name]
        css, _ = run(OLD, path, "bounded")
        row = {key: [] for key in commands}
        for i in range(2 * args.rounds):
            for key in reversed(commands) if (i + reverse) % 2 else commands:
                row[key].append(batch(commands[key], path, 2, css))
        rows[name] = row
        print(name, "complete", flush=True)
    data = dict(cpu=args.cpu, pin=PIN, rounds=args.rounds, iterations=2, cases=rows,
                rustc=sp.check_output(["rustc", "-V"], text=True).strip())
    suffix = "-confirm" if reverse else ""
    (BUILD / f"contrast-cycles{suffix}.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    collect(arguments())
