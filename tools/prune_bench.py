"""Measure target rejection, bare replacements and streamed selector products."""
import json
import os
import subprocess as sp

from leaf_bench import (BUILD, ROOT, PIN, STOCK, arguments, batch, compare, observation,
                        inputs as previous, run, unpack, verify)
from output_process import peak
from prune_spec import MODES

BIN = {"join": BUILD / "leaf-join-run", **{m: BUILD / f"prune-{m}-run" for m in MODES}}
CASES = {"bootstrap": 3, "bulma": 3, "extend_heavy": 6, "weave": 8,
         "prune_product": 8, "matrix": 6, "large": 6, "fontawesome": 8,
         "bootstrap-c": 3, "bulma-c": 3}
FIXTURES = ("product", "flags", "conflicts")


def save(label, data):
    (BUILD / f"prune-{label}.json").write_text(json.dumps(data, indent=2) + "\n")


def inputs():
    paths = previous()
    for name in FIXTURES:
        paths["prune_" + name] = ROOT / f"prune/{name}.scss"
    return paths


def check(paths):
    verify(paths, {})
    records = {}
    for name, path in paths.items():
        for style, suffix in (("expanded", ""), ("compressed", "-c")):
            mode = "stream" + suffix
            reference = run(STOCK, path, "compile" + suffix)
            for label, binary in BIN.items():
                css, log = run(binary, path, mode)
                compare(path, label, reference[0], css)
                compare(path, label + " stderr", reference[1], log)
            if name not in CASES and name not in ("chains", "repeated", "extend_guards") and not name.startswith("prune_"):
                continue
            lines = observation(BUILD / "prune-stream-counts", path, mode, reference, b"probe ")
            hist = {k: int(n) for _, n, k in (s.decode().split() for s in lines)}
            lines = observation(BUILD / "prune-observer", path, mode, reference, b"probe ")
            previous = {k: int(n) for _, n, k in (s.decode().split() for s in lines)}
            meters = {}
            for label in BIN:
                driver = "leaf-join" if label == "join" else f"prune-{label}"
                line, = observation(BUILD / f"{driver}-meter", path, mode, reference, b"TRAFFIC ")
                meter = unpack(line)
                meters[label] = dict(total=meter["total"], calls=meter["calls"],
                                     phases={k: meter["by_phase"][k] for k in
                                             ("rules", "expressions", "extend", "emit")})
            records.setdefault(name, {})[style] = dict(hist=hist, previous=previous, meters=meters)
        if name in records:
            print(name, {k: v["total"]["alloc"] for k, v in meters.items()}, flush=True)
    save("counts", dict(inputs=len(paths), cases=records))
    print("Matched stock in both styles across", len(paths), "inputs and", len(BIN), "builds.")


def memory(args, paths):
    os.sched_setaffinity(0, {args.cpu})
    rows = {}
    for name in CASES:
        if name.endswith("-c"):
            continue
        path = paths[name]
        css, _ = run(BIN["join"], path, "stream")
        rows[name] = {label: [] for label in BIN}
        for i in range(args.rounds):
            for label in reversed(BIN) if i % 2 else BIN:
                rows[name][label].append(peak((BIN[label], "stream"), path, css))
    save("memory", dict(cpu=args.cpu, rounds=args.rounds, peak_kib=rows))


def measure(args, paths):
    os.sched_setaffinity(0, {args.cpu})
    reverse = os.getenv("PRUNE_CONFIRM") == "1"
    rows = {}
    for name in reversed(CASES) if reverse else CASES:
        key = name.removesuffix("-c")
        mode = "stream-c" if key != name else "stream"
        path, n = paths[key], CASES[name]
        css, _ = run(BIN["join"], path, mode)
        samples = {label: [] for label in BIN}
        for i in range(2 * args.rounds):
            for label in reversed(BIN) if (i + reverse) % 2 else BIN:
                samples[label].append(batch((BIN[label], mode), path, n, css))
        rows[name] = dict(iterations=n, samples=samples)
        print(name, "done", flush=True)
    save("time-confirm" if reverse else "time",
         dict(cpu=args.cpu, pin=PIN, rounds=args.rounds, cases=rows,
              rustc=sp.check_output(["rustc", "-V"], text=True).strip()))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    if args.bench and os.getenv("PRUNE_MEMORY") == "1":
        memory(args, inputs())
    elif args.bench:
        measure(args, inputs())
    else:
        check(inputs())
