"""Compare the complete interpolation build with stock and experiment 41."""
import os
import subprocess as sp

from splice_bench import BIN, BUILD, PIN, arguments, batch, inputs, run, save


def measure(args):
    os.sched_setaffinity(0, {args.cpu})
    reverse = os.getenv("SPLICE_CONFIRM") == "1"
    files = inputs()
    rows = {}
    sizes = {"bootstrap": 5, "bulma": 4, "splice_raw": 48}
    commands = {"stock": (BUILD / "audit-stock", "compile"),
                "pos": (BIN["pos"], "stream"), "append": (BIN["append"], "stream")}
    for name in reversed(sizes) if reverse else sizes:
        path, n = files[name], sizes[name]
        css, _ = run(BIN["pos"], path, "stream")
        samples = {label: [] for label in commands}
        for i in range(2 * args.rounds):
            for label in reversed(commands) if (i + reverse) % 2 else commands:
                samples[label].append(batch(commands[label], path, n, css))
        rows[name] = dict(iterations=n, samples=samples)
        print(name, "done", flush=True)
    save("stock-confirm" if reverse else "stock",
         dict(cpu=args.cpu, pin=PIN, rounds=args.rounds, cases=rows,
              rustc=sp.check_output(["rustc", "-V"], text=True).strip()))


if __name__ == "__main__":
    measure(arguments())
