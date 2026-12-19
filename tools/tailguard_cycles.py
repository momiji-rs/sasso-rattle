"""Interleave longer Bulma compiles with streaming on and off in one binary."""
import json
import os
import subprocess as sp

from audit_time import PIN, arguments, batch
from tailguard_bench import BIN, BUILD, OLD, inputs, run


def collect(args):
    os.sched_setaffinity(0, {args.cpu})
    path = inputs()["bulma"]
    reverse = os.getenv("TAIL_CONFIRM") == "1"
    css, _ = run(OLD, path, "rows")
    samples = {"off": [], "stream": []}
    iterations = 12
    for i in range(2 * args.rounds):
        for mode in reversed(samples) if (i + reverse) % 2 else samples:
            samples[mode].append(batch((BIN, mode), path, iterations, css))
    data = dict(cpu=args.cpu, pin=PIN, rounds=args.rounds, iterations=iterations, bulma=samples,
                rustc=sp.check_output(["rustc", "-V"], text=True).strip())
    suffix = "-confirm" if reverse else ""
    (BUILD / f"tailguard-cycles{suffix}.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    collect(arguments())
