"""Compare loop specialization modes in one executable and against freeze."""
import json
import os

from partial_cases import BUILD, CASES, inputs
from partial_spec import MODES
from storage_bench import ALL_ENGINES, arguments, compare, measure, run, timed, verify as oracle

PREVIOUS = ALL_ENGINES["freeze"]
BIN = BUILD / "partial-run"


def verify(paths):
    oracle(paths, {"previous": PREVIOUS})
    for path in paths.values():
        for suffix in ("", "-c"):
            css, diagnostics = run(PREVIOUS, path, "direct" + suffix)
            for mode in MODES:
                out, log = run(BIN, path, mode + suffix)
                compare(path, mode, css, out)
                compare(path, mode + " stderr", diagnostics, log)
    print("Checked all partial modes against freeze in both styles.", flush=True)


def probes(path, binary, mode, expected):
    css, log = run(binary, path, mode)
    compare(path, "instrumented", expected, css)
    return {label: int(n) for _, n, label in
            (line.split() for line in log.decode().splitlines() if line.startswith("probe "))}


def profile(paths):
    rows = {}
    for name in CASES:
        p = paths[name]
        css, _ = run(PREVIOUS, p, "direct")
        row = {"profile": probes(p, BUILD / "partial-profile", "direct", css)}
        for mode in MODES[1:]:
            row[mode] = probes(p, BIN, "audit-" + mode, css)
        rows[name] = row
        print(name, {k: sum(n for label, n in counts.items() if label.startswith("hit."))
                     for k, counts in row.items() if k != "profile"})
    assert rows["formula"]["adaptive"]["hit.arithmetic/0"] == 4095
    assert rows["branch"]["adaptive"]["hit.logic/0"] == 4095
    assert rows["lookup_1024"]["adaptive"]["hit.get/0"] == 2047
    assert rows["rotate"]["adaptive"].get("hit.get/0", 0) == 0
    (BUILD / "partial-counts.json").write_text(json.dumps(rows, indent=2) + "\n")


def cases(confirm):
    for name in CASES[:-1]:
        if name in ("bootstrap", "bulma"):
            modes = MODES[1:]
        elif name in ("formula", "branch", "varying"):
            modes = ("literal", "all", "adaptive")
        elif name in ("lookup_64", "lookup_1024", "units"):
            modes = ("calls", "adaptive")
        else:
            modes = ("adaptive",)
        for mode in reversed(modes) if confirm else modes:
            yield mode, name, (BIN, "base"), (BIN, mode)
        if name in ("bootstrap", "bulma", "branch", "lookup_1024", "rotate"):
            yield "vs_freeze", name, (PREVIOUS, "direct"), (BIN, "adaptive")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        confirm = os.getenv("PARTIAL_CONFIRM") == "1"
        filename = "partial-confirm.json" if confirm else "partial.json"
        measure(args, paths, cases(confirm), filename, timed)
    else:
        verify(paths)
        profile(paths)
