"""Measure direct class resolution and single rule emission."""
import json
import os
import subprocess as sp

from utility_bench import (BUILD, ROOT, PIN, STOCK, arguments, batch, compare, observation,
                          inputs as previous, run, unpack, verify)
from output_process import peak
from leaf_spec import MODES

BIN = {"stable": BUILD / "utility-stable-run", **{m: BUILD / f"leaf-{m}-run" for m in MODES}}
CASES = {"bootstrap": 3, "utility_api": 5, "leaf_flat": 20, "leaf_join": 16,
         "bulma": 3, "fontawesome": 6, "large": 6, "extend_heavy": 4,
         "bootstrap-c": 3, "utility_api-c": 5}
FIXTURES = ("flat", "join", "groups", "values")


def save(label, data):
    (BUILD / f"leaf-{label}.json").write_text(json.dumps(data, indent=2) + "\n")


def inputs():
    paths = previous()
    for name in FIXTURES:
        paths["leaf_" + name] = ROOT / f"leaf/{name}.scss"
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
            if name not in CASES and name != "matrix" and not name.startswith("leaf_"):
                continue
            lines = observation(BUILD / "leaf-join-counts", path, mode, reference, b"probe ")
            hist = {k: int(n) for _, n, k in (s.decode().split() for s in lines)}
            meters = {}
            for label in BIN:
                driver = "utility-stable" if label == "stable" else f"leaf-{label}"
                line, = observation(BUILD / f"{driver}-meter", path, mode, reference, b"TRAFFIC ")
                meter = unpack(line)
                meters[label] = dict(total=meter["total"], calls=meter["calls"],
                                     phases={k: meter["by_phase"][k] for k in
                                             ("rules", "expressions", "extend", "emit")})
            records.setdefault(name, {})[style] = dict(hist=hist, meters=meters)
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
        css, _ = run(BIN["stable"], path, "stream")
        rows[name] = {label: [] for label in BIN}
        for i in range(args.rounds):
            for label in reversed(BIN) if i % 2 else BIN:
                rows[name][label].append(peak((BIN[label], "stream"), path, css))
    save("memory", dict(cpu=args.cpu, rounds=args.rounds, peak_kib=rows))


def measure(args, paths):
    os.sched_setaffinity(0, {args.cpu})
    reverse = os.getenv("LEAF_CONFIRM") == "1"
    rows = {}
    for name in reversed(CASES) if reverse else CASES:
        key = name.removesuffix("-c")
        mode = "stream-c" if key != name else "stream"
        path, n = paths[key], CASES[name]
        css, _ = run(BIN["stable"], path, mode)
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
    if args.bench and os.getenv("LEAF_MEMORY") == "1":
        memory(args, inputs())
    elif args.bench:
        measure(args, inputs())
    else:
        check(inputs())
