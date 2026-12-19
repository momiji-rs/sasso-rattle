"""Separate builtin dispatch, argument binding, lexical lookup and fusion."""
import json
import os

from intrinsic_cases import BUILD, inputs
from intrinsic_spec import MODES
from output_process import measure_processes
from partial_bench import arguments, compare, measure, probes, run, timed
from storage_bench import STOCK, verify

BIN = BUILD / "intrinsic-run"
PREVIOUS = BUILD / "recipe-run"
MATRIX = {
    "bootstrap": ("names", "all"),
    "bulma": MODES[1:],
    "fontawesome": ("all",),
    "large": ("all",),
    "tones": ("dispatch", "bind", "all"),
    "computed": ("dispatch", "bind"),
    "ratios": ("ratio",),
    "tiny": ("keys",),
    "first": ("keys",),
    "last": ("keys",),
    "changing_key": ("keys",),
}


def check(paths):
    # Reuse the stock/Dart checks including the two pre-existing adjustments.
    verify(paths, {})
    rows = {}
    for name, path in paths.items():
        for suffix in ("", "-c"):
            css, log = run(STOCK, path, "compile" + suffix)
            for binary, mode in [(PREVIOUS, "reuse"), *((BIN, m) for m in MODES)]:
                out, stderr = run(binary, path, mode + suffix)
                compare(path, mode, css, out)
                compare(path, mode + " stderr", log, stderr)
            if not suffix:
                rows[name] = probes(path, BIN, "audit-all", css)
                if name in MATRIX or name.startswith("intrinsic_"):
                    print(name, rows[name], flush=True)
    assert rows["tones"]["intrinsic.bind/0"] == 4096
    assert rows["computed"]["intrinsic.dispatch/0"] == 4096
    assert rows["ratios"]["intrinsic.ratio/0"] == 4096
    for name in ("tiny", "first", "last", "changing_key"):
        assert rows[name]["intrinsic.keys/0"] == 1024
    assert rows["intrinsic_shadow"]["intrinsic.bind/0"] == 1
    (BUILD / "intrinsic-counts.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(f"Checked {len(paths)} inputs, both styles and {len(MODES)} modes.")


def comparisons(confirm):
    for name, modes in MATRIX.items():
        for mode in reversed(modes) if confirm else modes:
            yield mode, name, (BIN, "base"), (BIN, mode)
        if "bind" in modes:
            yield "bind_vs_dispatch", name, (BIN, "dispatch"), (BIN, "bind")
        yield "vs_recipe", name, (PREVIOUS, "reuse"), (BIN, "all")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        confirm = os.getenv("INTRINSIC_CONFIRM") == "1"
        filename = "intrinsic-confirm.json" if confirm else "intrinsic.json"
        measure(args, paths, comparisons(confirm), filename, timed)
    elif os.getenv("INTRINSIC_PROCESS") == "1":
        engines = {"stock": (STOCK, "compile"), "previous": (PREVIOUS, "reuse"),
                   "base": (BIN, "base"), "all": (BIN, "all")}
        measure_processes(args, paths, engines, tuple(MATRIX), "intrinsic")
    else:
        check(paths)
