"""Measure whole-function specialization on top of the experiment 13 native loops."""
import json
import os
import subprocess as sp
from time import perf_counter_ns

from aot_bench import BUILD, ROOT, STOCK, arguments, compare, inputs, measure, run, timed

BIN = BUILD / "function-run"
MODES = ("base", "call", "leaf")
CASES = ("bootstrap", "bulma", "fontawesome", "series", "series_long", "repeat", "unique", "scalar")


def fixtures():
    paths = inputs()
    for name in ("scalar", "train", "guards"):
        paths["fn_guards" if name == "guards" else name] = ROOT / "functions" / f"{name}.scss"
    return paths


def audit(path, mode, expected):
    css, log = run(BIN, path, "audit-" + mode)
    compare(path, "counters", expected, css)
    return {key: int(n) for _, n, key in
            (line.split() for line in log.decode().splitlines() if line.startswith("probe "))}


def verify(paths):
    dart = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", *paths.values()]))
    counts = {}
    for (name, path), styles in zip(paths.items(), dart, strict=True):
        counts[name] = {}
        for suffix, source in zip(("", "-c"), styles, strict=True):
            stock, stderr = run(STOCK, path, "compile" + suffix)
            oracle = source.encode()
            if (name, suffix) == ("bootstrap", "-c"):
                banner, sep, body = oracle.partition(b"*/")
                assert sep and banner.count(b"\n") == 4
                oracle = banner.replace(b"\n", b"\n  ") + sep + body
            compare(path, "Dart Sass", oracle, stock)
            for mode in MODES:
                css, diagnostics = run(BIN, path, mode + suffix)
                compare(path, mode, stock, css)
                compare(path, mode + " stderr", stderr, diagnostics)
                if not suffix:
                    counts[name][mode] = audit(path, mode, stock)
    assert counts["bootstrap"]["base"]["body.divide/2"] == 1766
    assert counts["bootstrap"]["call"]["call.divide/2"] == 1707
    assert counts["bootstrap"]["leaf"]["leaf.divide/2"] == 1351
    assert counts["bulma"]["call"]["call.powerNumber/2"] == 537
    assert counts["unique"]["call"]["call.weighted/1"] == 1024
    assert counts["repeat"]["call"]["call.weighted/1"] == 16
    assert counts["scalar"]["leaf"]["leaf.affine/1"] == 10000
    assert counts["series_long"]["call"]["call.series/2"] == 10
    assert counts["loop_guards"]["leaf"]["fallback.count-down/2"] == 2
    guards = counts["fn_guards"]["leaf"]
    assert {k: v for k, v in guards.items() if not k.startswith("body.")} == {
        "call.magnitude/1": 1, "call.renamed/1": 2, "fallback.bounded/1": 1,
        "fallback.magnitude/1": 1, "fallback.renamed/1": 1, "leaf.bounded/1": 1,
        "leaf.renamed/1": 1, "leaf.renamed/3": 1,
    }
    (BUILD / "function-counts.json").write_text(json.dumps(counts, indent=2) + "\n")
    print(f"Verified {len(paths)} inputs in both styles and all three modes.", flush=True)


def cases(confirm):
    for name in CASES:
        for mode in (("leaf", "call") if confirm else ("call", "leaf")):
            yield mode, name, (BIN, "base"), (BIN, mode)


def processes(args, paths):
    rows = {}
    for name in CASES:
        row = {mode: [] for mode in MODES}
        for i in range(2 * args.rounds):
            for mode in reversed(MODES) if i % 2 else MODES:
                start = perf_counter_ns()
                sp.run([BIN, mode, paths[name], "0"], stdout=sp.DEVNULL, stderr=sp.DEVNULL, check=True)
                row[mode].append((perf_counter_ns() - start) / 1000)
        rows[name] = row
    (BUILD / f"function-process-{args.cpu}.json").write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = fixtures()
    verify(paths)
    if args.bench:
        confirm = os.getenv("FUNCTION_CONFIRM") == "1"
        measure(args, paths, cases(confirm), "function-confirm.json" if confirm else "function.json", timed)
        processes(args, paths)
