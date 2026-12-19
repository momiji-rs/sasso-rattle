"""Compare argument evaluation policies against the thin selector layout."""
import json
import os
import subprocess as sp

from arguments_spec import MODES
from segments_bench import (BUILD, ROOT, PIN, STOCK, arguments, batch, compare, observation,
                            inputs as previous, run, unpack, verify)

BIN = {"thin": BUILD / "segments-thin-run", **{m: BUILD / f"arguments-{m}-run" for m in MODES}}
CHECK = {**BIN, "scratch": BUILD / "arg-scratch-run"}
SCRATCH_CASES = {"bootstrap": 4, "bulma": 4, "arg_global": 16, "large": 6, "fontawesome": 8}
CASES = {"bootstrap": 3, "bulma": 3, "arg_calls": 12, "large": 5, "fontawesome": 6,
         "bootstrap-c": 3, "bulma-c": 3}


def save(label, data):
    (BUILD / f"arguments-{label}.json").write_text(json.dumps(data, indent=2) + "\n")


def inputs():
    paths = previous()
    paths["finish_mixed"] = ROOT / "finish/mixed.scss"
    for name in ("calls", "guards", "late", "global"):
        paths["arg_" + name] = ROOT / f"arguments/{name}.scss"
    return paths


def check(paths):
    verify(paths, {})
    records = {}
    for name, path in paths.items():
        for style, suffix in (("expanded", ""), ("compressed", "-c")):
            mode = "stream" + suffix
            reference = run(STOCK, path, "compile" + suffix)
            for label, binary in CHECK.items():
                css, log = run(binary, path, mode)
                compare(path, label, reference[0], css)
                compare(path, label + " stderr", reference[1], log)
            if name not in {*CASES, *SCRATCH_CASES, "arg_guards", "arg_late"}:
                continue
            lines = observation(BUILD / "arguments-counts", path, mode, reference, b"probe ")
            hist = {k: int(n) for _, n, k in (s.decode().split() for s in lines)}
            meters = {}
            for key, driver in (("thin", "segments-thin"), ("pos", "arguments"), ("scratch", "arg-scratch")):
                line, = observation(BUILD / f"{driver}-meter", path, mode, reference, b"TRAFFIC ")
                meter = unpack(line)
                meters[key] = dict(total=meter["total"], arguments=meter["by_phase"]["arguments"],
                                   calls=meter["calls"]["eval_call_args_inner"])
            row = dict(hist=hist, meters=meters)
            records.setdefault(name, {})[style] = row
        if name in records:
            print(name, {k: v["arguments"]["alloc"] for k, v in meters.items()}, flush=True)
    save("counts", dict(inputs=len(paths), cases=records))
    print("Matched stock in both styles across", len(paths), "inputs and", len(CHECK), "builds.")


def measure(args, paths):
    os.sched_setaffinity(0, {args.cpu})
    reverse = os.getenv("ARGUMENTS_CONFIRM") == "1"
    scratch = os.getenv("ARGUMENTS_SCRATCH") == "1"
    cases = SCRATCH_CASES if scratch else CASES
    builds = {k: CHECK[k] for k in ("thin", "pos", "scratch")} if scratch else BIN
    rows = {}
    for name in reversed(cases) if reverse else cases:
        key = name.removesuffix("-c")
        mode = "stream-c" if key != name else "stream"
        path, n = paths[key], cases[name]
        css, _ = run(BIN["thin"], path, mode)
        samples = {label: [] for label in builds}
        for i in range(2 * args.rounds):
            for label in reversed(builds) if (i + reverse) % 2 else builds:
                samples[label].append(batch((builds[label], mode), path, n, css))
        rows[name] = dict(iterations=n, samples=samples)
        print(name, "done", flush=True)
    label = "scratch" if scratch else "time"
    save(label + ("-confirm" if reverse else ""),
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
