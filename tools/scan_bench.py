"""Compare guarded map scans with experiment 35."""
import json
import os
import re
import subprocess as sp

from contrast_bench import (BUILD, ROOT, STOCK, arguments, compare, inputs as previous,
                            measure, run, timed, verify)
from partial_bench import probes
from scan_spec import MODES

OLD = BUILD / "contrast-run"
BIN = BUILD / "scan-run"
WORK = {
    "scan_skip": (21, "20", "measure"),
    "scan_mixed": (21, "2", "measure"),
    "scan_enter": (21, "0", "measure"),
    "scan_short": (2, "2", "measure"),
    "scan_wide": (65, "2", "measure"),
    "scan_observed": (21, "2", "observed"),
}
CASES = ("bootstrap", "bulma", "fontawesome", "large", *WORK)
GUARDS = ("scan_guards", "scan_outer", "scan_function", "scan_nested")


def inputs():
    paths = previous()
    assert not set(paths).intersection((*WORK, *GUARDS))
    paths["scan_guards"] = ROOT / "scan/guards.scss"
    folder = BUILD / "scan-work"
    folder.mkdir(exist_ok=True)
    (folder / "_score.scss").write_bytes((ROOT / "scan/_score.scss").read_bytes())
    source = (ROOT / "scan/work.scss").read_text()
    def save(name, text):
        path = folder / f"{name}.scss"
        path.write_text(text)
        paths[name] = path

    for name, (width, limit, function) in WORK.items():
        palette = ", ".join(f"k{i}: {i * 100 // (width - 1)}%" for i in range(width))
        save(name, source.replace("PALETTE", palette).replace("FUNCTION", function)
             .replace("BATCHES", str(1050 // width)).replace("LIMIT", limit))

    # A loop-local write must never replace an observable outer assignment.
    short = paths["scan_short"].read_text().replace("through 525", "through 6")
    save("scan_outer", short.replace("$hits: 0;", "$hits: 0; $ratio: -1;")
         .replace("total: $hits;", "total: $hits $ratio;"))
    # Share the same map across two callables with opposite numeric results.
    loop = short[short.index("    @each"):short.index("  }\n  total:")]
    save("scan_function", short.replace(loop, loop + loop.replace("score.measure", "score.alternative")))
    # A selected body can start another scan and replace the evaluator's row table.
    inner = loop.replace("$shades", "(a: 10%, b: 20%, c: 30%)")
    for var in ("key", "item", "fg", "ratio", "light", "value"):
        inner = inner.replace("$" + var, "$inner-" + var)
    save("scan_nested", short.replace("$hits: $hits + 1;", inner))
    return paths


def error_check():
    failure = ROOT / "scan/error.scss"
    dart = json.loads(sp.check_output(["node", ROOT / "lists/oracle.cjs", failure]))

    def fail(binary, mode):
        p = sp.run([BUILD / binary, mode], input=(str(failure) + "\n").encode(), capture_output=True, check=True)
        return p.stdout, p.stderr

    ref = fail("contrast-spec", "all")
    for mode in MODES:
        assert fail("scan-spec", mode) == ref
    for line, error in zip(ref[0].decode().splitlines(), dart["errors"], strict=True):
        match = re.match(r'^Err\(Error \{ message: (".*?"), line: (\d+), col: (\d+),', line)
        assert match and json.loads(match[1]) == error[0]
        assert list(map(int, match.groups()[1:])) == error[1:]
    return dict(version=dart["version"], dart=dart["errors"])


def check(paths):
    verify(paths, {})
    rows = {}
    for name, path in paths.items():
        for suffix, style in (("", "expanded"), ("-c", "compressed")):
            css, log = run(OLD, path, "all" + suffix)
            stock, stderr = run(STOCK, path, "compile" + suffix)
            compare(path, "stock", stock, css)
            compare(path, "stock stderr", stderr, log)
            row = {}
            for mode in MODES:
                out, diagnostics = run(BIN, path, mode + suffix)
                compare(path, mode, css, out)
                compare(path, mode + " stderr", log, diagnostics)
                if name in (*CASES, *GUARDS):
                    row[mode] = probes(path, BUILD / "scan-profile", mode + suffix, css)
            if row:
                rows.setdefault(name, {})[style] = row
                if not suffix:
                    print(name, {k: n for k, n in row["rows"].items()
                                 if k.startswith("scan.")}, flush=True)
    result = dict(inputs=len(paths), errors=error_check(), cases=rows)
    (BUILD / "scan-counts.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"Verified {len(paths)} inputs and one error across all modes in both styles.")


def cases():
    for name in CASES:
        variants = MODES if name == "bulma" else ("lazy", "rows") if name in WORK else ("rows",)
        for mode in variants:
            yield mode, name, (OLD, "all"), (BIN, mode)


def controls():
    for name in ("bootstrap", "bulma", "fontawesome", "large"):
        yield "rows", name, (STOCK, "compile"), (BIN, "rows")


def paired():
    for name in ("bootstrap", "bulma", *WORK):
        for mode in (MODES[1:] if name == "bulma" else ("rows",)):
            yield mode, name, (BIN, "off"), (BIN, mode)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        confirm = os.getenv("SCAN_CONFIRM") == "1"
        control = os.getenv("SCAN_CONTROL") == "1"
        same = os.getenv("SCAN_PAIRED") == "1"
        assert not (same and control)
        workloads = list(paired() if same else controls() if control else cases())
        if confirm:
            workloads.reverse()
        label = "scan-paired" if same else "scan-control" if control else "scan"
        measure(args, paths, workloads, label + ("-confirm" if confirm else "") + ".json", timed)
    else:
        check(paths)
