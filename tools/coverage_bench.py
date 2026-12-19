"""Measure borrowed selector comparisons with the same full compile drivers as experiment 45."""
import json
import os
import subprocess as sp

from profile46_extend import BASE, FIELDS, GROUPS, METHODS, STEPS
from prune_bench import (BUILD, ROOT, PIN, STOCK, arguments, batch, compare, observation,
                         inputs as previous, run, unpack, verify)

BIN = {"stream": BUILD / "prune-stream-run", "borrowed": BUILD / "coverage-run",
       "names": BUILD / "coverage-names-run"}
CASES = {"bootstrap": 3, "bulma": 3, "extend_heavy": 12, "weave": 14,
         "prune_product": 12, "matrix": 8, "large": 14, "fontawesome": 18,
         "bootstrap-c": 3, "bulma-c": 3}


LONG = {"bootstrap": 12, "bulma": 12, "extend_heavy": 48}


def save(label, data):
    (BUILD / f"coverage-{label}.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def inputs():
    return previous() | {"parents": ROOT / "coverage/parents.scss"}


def check(paths):
    verify(paths, {})
    cases = {}
    for name, path in paths.items():
        for style, suffix in (("expanded", ""), ("compressed", "-c")):
            mode = "stream" + suffix
            reference = run(STOCK, path, "compile" + suffix)
            for label, binary in BIN.items():
                css, log = run(binary, path, mode)
                compare(path, label, reference[0], css)
                compare(path, label + " stderr", reference[1], log)
            if name not in CASES and name not in ("parents", "extend_guards", "chains"):
                continue
            meters = {}
            for label, binary in BIN.items():
                meter = BUILD / binary.name.replace("-run", "-meter")
                line, = observation(meter, path, mode, reference, b"TRAFFIC ")
                record = unpack(line)
                meters[label] = dict(total=record["total"], calls=record["calls"], extend=record["by_phase"]["extend"])
            details = {}
            for label in ("borrowed", "names"):
                meter = BUILD / BIN[label].name.replace("-run", "-extend-meter")
                line, = observation(meter, path, mode, reference, b"TRAFFIC ")
                traffic, calls, _ = json.loads(line.removeprefix(b"TRAFFIC "))
                phases = [traffic[GROUPS.index("extend") + 1], *traffic[BASE:]]
                assert {k: sum(r[i] for r in phases) for i, k in enumerate(FIELDS)} == meters[label]["extend"]
                details[label] = {}
                for step in ("complex_is_superselector", "complex_specificity"):
                    i = STEPS.index(step)
                    costs = dict(zip(FIELDS, traffic[BASE + i], strict=True))
                    details[label][step] = dict(calls=calls[len(METHODS) + i], costs=costs)
                assert meters["stream"]["calls"] == meters[label]["calls"]
            cases.setdefault(name, {})[style] = dict(meters=meters, details=details)
        if name in cases:
            print(name, [m["total"]["alloc"] for m in meters.values()], flush=True)
    save("counts", dict(inputs=len(paths), cases=cases))
    print("Matched stock in both styles across", len(paths), "inputs.", flush=True)


def measure(args, paths, binaries=BIN, short=CASES, extended=LONG, prefix="COVERAGE", store=save):
    os.sched_setaffinity(0, {args.cpu})
    reverse = os.getenv(prefix + "_CONFIRM") == "1"
    long = os.getenv(prefix + "_LONG") == "1"
    sizes = extended if long else short
    rows = {}
    for name in reversed(sizes) if reverse else sizes:
        key = name.removesuffix("-c")
        mode = "stream-c" if key != name else "stream"
        path, n = paths[key], sizes[name]
        css, _ = run(next(iter(binaries.values())), path, mode)
        commands = {k: (b, mode) for k, b in binaries.items()}
        if not long and name in extended:
            commands["stock"] = (BUILD / "audit-stock", "compile")
        samples = {k: [] for k in commands}
        for i in range(2 * args.rounds):
            for label in reversed(commands) if (i + reverse) % 2 else commands:
                samples[label].append(batch(commands[label], path, n, css))
        rows[name] = dict(iterations=n, samples=samples)
        print(name, "done", flush=True)
    store(("long" if long else "time") + ("-confirm" if reverse else ""),
         dict(cpu=args.cpu, pin=PIN, rounds=args.rounds, cases=rows,
              rustc=sp.check_output(["rustc", "-V"], text=True).strip()))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    if args.bench:
        measure(args, inputs())
    else:
        check(inputs())
