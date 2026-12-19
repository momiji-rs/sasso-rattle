"""Alternate the thin layout with experiment 37 or stock, using the same compile count per side."""
import os
import subprocess as sp

from segments_bench import BIN, BUILD, PIN, arguments, batch, inputs, run, save


def measure(args):
    os.sched_setaffinity(0, {args.cpu})
    files = inputs()
    reverse = os.getenv("SEGMENTS_CONFIRM") == "1"
    cases = {}
    if os.getenv("SEGMENTS_STOCK") == "1":
        label = "stock"
        lengths = {"bootstrap": 3, "bulma": 2, "extend_heavy": 16}
        baseline = ("stock", (BUILD / "audit-stock", "compile"))
    else:
        label = "pairs"
        lengths = {"bootstrap": 8, "bulma": 8, "extend_heavy": 32}
        baseline = ("owned", (BIN["owned"], "stream"))
    commands = dict([baseline, ("thin", (BIN["thin"], "stream"))])
    for name in reversed(lengths) if reverse else lengths:
        path = files[name]
        css, _ = run(BIN["owned"], path, "stream")
        samples = {k: [] for k in commands}
        for i in range(2 * args.rounds):
            for layout in reversed(samples) if (i + reverse) % 2 else samples:
                cmd = commands[layout]
                samples[layout].append(batch(cmd, path, lengths[name], css))
        print(name, "done", flush=True)
        cases[name] = dict(iterations=lengths[name], samples=samples)
    save(label + ("-confirm" if reverse else ""),
         dict(cpu=args.cpu, pin=PIN, rounds=args.rounds, cases=cases,
              rustc=sp.check_output(["rustc", "-V"], text=True).strip()))


if __name__ == "__main__":
    measure(arguments())
