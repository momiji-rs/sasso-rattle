"""Compare the direct rule build with stock and experiment 43."""
import os
import subprocess as sp

from leaf_bench import BIN, BUILD, PIN, arguments, batch, inputs, run, save


def measure(args):
    os.sched_setaffinity(0, {args.cpu})
    reverse = os.getenv("LEAF_CONFIRM") == "1"
    files = inputs()
    rows = {}
    sizes = {"bootstrap": 5, "bulma": 4, "utility_api": 6, "large": 12, "leaf_join": 24,
             "fontawesome": 16, "extend_heavy": 8}
    commands = {"stock": (BUILD / "audit-stock", "compile"),
                "stable": (BIN["stable"], "stream"), "join": (BIN["join"], "stream")}
    kind = "stock"
    for name in reversed(sizes) if reverse else sizes:
        path, n = files[name], sizes[name]
        css, _ = run(BIN["stable"], path, "stream")
        samples = {label: [] for label in commands}
        for i in range(2 * args.rounds):
            for label in reversed(commands) if (i + reverse) % 2 else commands:
                samples[label].append(batch(commands[label], path, n, css))
        rows[name] = dict(iterations=n, samples=samples)
        print(name, "done", flush=True)
    save(kind + ("-confirm" if reverse else ""),
         dict(cpu=args.cpu, pin=PIN, rounds=args.rounds, cases=rows,
              rustc=sp.check_output(["rustc", "-V"], text=True).strip()))


if __name__ == "__main__":
    measure(arguments())
