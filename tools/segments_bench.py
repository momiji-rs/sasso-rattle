"""Compare immutable selector representations with experiment 37."""
import json
import os
from statistics import median
import subprocess as sp

from audit_inputs import unpack
from audit_time import PIN, arguments, batch
from output_process import peak
from segments_spec import MODES
from tailguard_bench import BUILD, ROOT, STOCK, compare, inputs as previous, run, verify

BIN = {"owned": BUILD / "tailguard-run", **{k: BUILD / f"segments-{k}-run" for k in MODES}}
CASES = ("bootstrap", "bulma", "extend_heavy", "weave", "parse", "fontawesome", "large")
WORK = ("parse", "weave", "guards")


def inputs():
    paths = previous()
    for name in WORK:
        key = name if name != "guards" else "segment_guards"
        assert key not in paths
        paths[key] = ROOT / f"segments/{name}.scss"
    return paths


def save(label, data):
    (BUILD / f"segments-{label}.json").write_text(json.dumps(data, indent=2) + "\n")


def observation(binary, path, mode, reference, tag):
    css, log = run(binary, path, mode)
    compare(path, binary.name, reference[0], css)
    lines = log.splitlines(keepends=True)
    clean = b"".join(line for line in lines if not line.startswith(tag))
    compare(path, binary.name + " stderr", reference[1], clean)
    return [line for line in lines if line.startswith(tag)]


def check(paths):
    verify(paths, {})
    records = {}
    for name, path in paths.items():
        for style, suffix in (("expanded", ""), ("compressed", "-c")):
            mode = "stream" + suffix
            reference = run(STOCK, path, "compile" + suffix)
            for layout, binary in BIN.items():
                css, log = run(binary, path, mode)
                compare(path, layout, reference[0], css)
                compare(path, layout + " stderr", reference[1], log)
                if name not in (*CASES, "segment_guards"):
                    continue
                lines = observation(BUILD / f"segments-{layout}-counts", path, mode, reference, b"probe ")
                hist = {key: int(n) for _, n, key in (s.decode().split() for s in lines)}
                meter = "audit-tailguard-meter" if layout == "owned" else f"segments-{layout}-meter"
                line, = observation(BUILD / meter, path, mode, reference, b"TRAFFIC ")
                counts = unpack(line)
                records.setdefault(name, {}).setdefault(style, {})[layout] = dict(
                    hist=hist, total=counts["total"], extend=counts["by_phase"]["extend"], calls=counts["calls"])
        if name in records:
            print(name, {k: v["total"]["alloc"] for k, v in records[name]["expanded"].items()}, flush=True)
    save("counts", dict(inputs=len(paths), cases=records))
    print("Verified", len(paths), "inputs in both styles")


def measure(args, paths):
    os.sched_setaffinity(0, {args.cpu})
    reverse = os.getenv("SEGMENTS_CONFIRM") == "1"
    rows = {}
    for name in reversed(CASES) if reverse else CASES:
        path = paths[name]
        for suffix in (("", "-c") if name in ("bootstrap", "bulma") else ("",)):
            mode = "stream" + suffix
            css, _ = run(BIN["owned"], path, mode)
            trial = batch((BIN["owned"], mode), path, 2, css)
            iterations = min(128, max(2, round(100_000_000 / trial["cycles"])))
            samples = {key: [] for key in BIN}
            for i in range(2 * args.rounds):
                for key in reversed(BIN) if (i + reverse) % 2 else BIN:
                    samples[key].append(batch((BIN[key], mode), path, iterations, css))
            label = name + suffix
            rows[label] = dict(iterations=iterations, samples=samples)
            print(label, {k: round(median(s["us"] for s in v)) for k, v in samples.items()}, flush=True)
    save("time-confirm" if reverse else "time",
         dict(cpu=args.cpu, pin=PIN, rounds=args.rounds, cases=rows,
              rustc=sp.check_output(["rustc", "-V"], text=True).strip()))


def memory(args, paths):
    os.sched_setaffinity(0, {args.cpu})
    rows = {}
    for name in CASES:
        path = paths[name]
        css, _ = run(BIN["owned"], path, "stream")
        rows[name] = {key: [] for key in BIN}
        for i in range(args.rounds):
            for key in reversed(BIN) if i % 2 else BIN:
                rows[name][key].append(peak((BIN[key], "stream"), path, css))
    save("memory", dict(cpu=args.cpu, rounds=args.rounds, peak_kib=rows))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if not args.bench:
        check(paths)
    elif os.getenv("SEGMENTS_MEMORY") == "1":
        memory(args, paths)
    else:
        measure(args, paths)
