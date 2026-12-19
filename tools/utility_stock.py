"""Compare the complete loop build with stock and experiment 42."""
import os
import subprocess as sp

from utility_bench import BIN, BUILD, PIN, arguments, batch, inputs, run, save


def measure(args):
    os.sched_setaffinity(0, {args.cpu})
    reverse = os.getenv("UTILITY_CONFIRM") == "1"
    files = inputs()
    rows = {}
    sizes = {"bootstrap": 5, "bulma": 4, "utility_api": 6}
    commands = {"stock": (BUILD / "audit-stock", "compile"),
                "append": (BIN["append"], "stream"), "stable": (BIN["stable"], "stream")}
    kind = "stock"
    if os.getenv("UTILITY_CONTROL") == "1":
        kind = "control"
        sizes = {"large": 16, "fontawesome": 20, "bulma": 4}
        # Bracket the candidate with two invocations of the very same binary.
        commands = {k: commands[k] for k in ("append", "stable")}
        commands["repeat"] = commands["append"]
    for name in reversed(sizes) if reverse else sizes:
        path, n = files[name], sizes[name]
        css, _ = run(BIN["append"], path, "stream")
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
