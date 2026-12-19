"""Measure selector filtering and direct list construction against experiment 39."""
import json
import os
import subprocess as sp

from segments_bench import (BUILD, ROOT, STOCK, PIN, arguments, batch, compare, inputs as previous,
                            observation, run, unpack, verify)
from finish_spec import MODES

BIN = {"thin": BUILD / "segments-thin-run", **{m: BUILD / f"finish-{m}-run" for m in MODES}}
CASES = {"bootstrap": 4, "bulma": 4, "extend_heavy": 16, "weave": 16, "parse": 64,
         "bootstrap-c": 3, "bulma-c": 3, "parse-c": 64}


def save(label, data):
    (BUILD / f"finish-{label}.json").write_text(json.dumps(data, indent=2) + "\n")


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
            if name not in {*CASES, "fontawesome", "large", "finish_mixed", "segment_guards"}:
                continue
            lines = observation(BUILD / "finish-counts", path, mode, reference, b"probe ")
            hist = {key: int(n) for _, n, key in (s.decode().split() for s in lines) if key.startswith("finish.")}
            meters = {}
            for label, binary in BIN.items():
                meter = BUILD / (binary.name.removesuffix("-run") + "-meter")
                line, = observation(meter, path, mode, reference, b"TRAFFIC ")
                counts = unpack(line)
                meters[label] = dict(total=counts["total"], extend=counts["by_phase"]["extend"], calls=counts["calls"])
            records.setdefault(name, {})[style] = dict(hist=hist, meters=meters)
        if name in records:
            print(name, hist, {k: v["total"]["alloc"] for k, v in meters.items()}, flush=True)
    save("counts", dict(inputs=len(paths), cases=records))


def measure(args, paths):
    os.sched_setaffinity(0, {args.cpu})
    reverse = os.getenv("FINISH_CONFIRM") == "1"
    rows = {}
    for name in reversed(CASES) if reverse else CASES:
        key = name.removesuffix("-c")
        mode = "stream-c" if key != name else "stream"
        path, n = paths[key], CASES[name]
        commands = BIN.copy()
        if key == "parse":
            commands["owned"] = BUILD / "tailguard-run"
        css, _ = run(BIN["thin"], path, mode)
        samples = {label: [] for label in commands}
        for i in range(2 * args.rounds):
            for label in reversed(commands) if (i + reverse) % 2 else commands:
                samples[label].append(batch((commands[label], mode), path, n, css))
        rows[name] = dict(iterations=n, samples=samples)
        print(name, "done", flush=True)
    save("time-confirm" if reverse else "time",
         dict(cpu=args.cpu, pin=PIN, rounds=args.rounds, cases=rows,
              rustc=sp.check_output(["rustc", "-V"], text=True).strip()))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = previous()
    paths["finish_mixed"] = ROOT / "finish/mixed.scss"
    if args.bench:
        measure(args, paths)
    else:
        check(paths)
