"""Compare fresh lowering, retained plans and native kernels in one Rust binary."""
import json
import os
import subprocess as sp
from time import perf_counter_ns

from template_bench import BUILD, ROOT, STOCK, arguments, compare, fixtures, measure, run, timed

BIN = BUILD / "aot-run"
MODES = ("tree", "vm", "reuse", "native")
FIELDS = ("attempts", "lowerings", "reuses", "rejections", "vm", "native", "bailouts", "steps")


def inputs():
    paths = fixtures()
    long = BUILD / "series-long.scss"
    long.write_text(paths["series"].read_text().replace("series(128,", "series(640,"))
    paths.update(series_long=long, changed=ROOT / "aot/changed.scss")
    return paths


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
                if not suffix and mode != "tree":
                    css, log = run(BIN, path, "audit-" + mode)
                    compare(path, "counter run", stock, css)
                    row, = [json.loads(s[11:]) for s in log.splitlines() if s.startswith(b"AOT_COUNTS ")]
                    counts[name][mode] = dict(zip(FIELDS, row, strict=True))
        vm, reuse, native = counts[name].values()
        assert vm["steps"] == reuse["steps"] == native["steps"], name
        assert native["vm"] + native["native"] == reuse["vm"] == vm["vm"], name
        assert native["bailouts"] == reuse["bailouts"] == vm["bailouts"], name
    assert counts["bootstrap"]["native"]["native"] == 1235
    assert counts["fontawesome"]["native"]["vm"] == 113
    assert counts["bulma"]["native"]["attempts"] == 0
    assert counts["series_long"]["native"]["native"] == 10
    assert counts["loop_guards"]["native"]["bailouts"] == 1
    changed = counts["changed"]["native"]
    assert (changed["native"], changed["vm"], changed["rejections"]) == (2, 2, 1)
    (BUILD / "aot-counts.json").write_text(json.dumps(counts, indent=2) + "\n")
    print(f"Verified {len(paths)} inputs in both styles, four modes and loop counters.", flush=True)


def cases(confirm):
    for name in ("bootstrap", "series", "series_long", "fontawesome", "bulma"):
        pairs = [("vm", "native")]
        if name != "bulma":
            pairs += [("vm", "reuse"), ("reuse", "native"), ("tree", "native")]
        for a, b in reversed(pairs) if confirm else pairs:
            yield a + "-" + b, name, (BIN, a), (BIN, b)


def processes(args, paths):
    # Include process startup, entry I/O, imports and output.
    rows = {}
    for name in ("bootstrap", "series", "series_long", "fontawesome", "bulma"):
        row = {mode: [] for mode in MODES}
        for i in range(2 * args.rounds):
            for mode in reversed(MODES) if i % 2 else MODES:
                start = perf_counter_ns()
                sp.run([BIN, mode, paths[name], "0"], stdout=sp.DEVNULL, stderr=sp.DEVNULL, check=True)
                row[mode].append((perf_counter_ns() - start) / 1000)
        rows[name] = row
    (BUILD / f"aot-process-{args.cpu}.json").write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    verify(paths)
    if args.bench:
        confirm = os.getenv("AOT_CONFIRM") == "1"
        measure(args, paths, cases(confirm), "aot-confirm.json" if confirm else "aot.json", timed)
        processes(args, paths)
