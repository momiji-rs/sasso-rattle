"""Test and time static call arguments independently of the general cache."""
import json
import os

from output_process import measure_processes
from partial_bench import (BIN, BUILD, PREVIOUS, arguments, compare, inputs, measure, probes,
                           profile, run, timed, verify)
from partial_spec import RECIPES

RECIPE = BUILD / "recipe-run"


def check(paths):
    verify(paths)
    profile(paths)
    rows = {}
    for name, path in paths.items():
        for suffix in ("", "-c"):
            css, log = run(PREVIOUS, path, "direct" + suffix)
            for mode in RECIPES:
                out, stderr = run(RECIPE, path, mode + suffix)
                compare(path, mode, css, out)
                compare(path, mode + " stderr", log, stderr)
            if not suffix:
                rows[name] = probes(path, RECIPE, "audit-reuse", css)
    assert rows["swap"]["recipe.get/0"] == 16
    assert rows["swap"]["recipe.reused/0"] == 2032
    assert rows["lookup_1024"]["recipe.reused/0"] == 2047
    assert "recipe.reused/0" not in rows["rotate"]
    assert "recipe.map-get/0" not in rows["shadow"]
    assert rows["shadow"]["recipe.channel/0"] == 24
    (BUILD / "recipe-counts.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(f"Checked {len(paths)} inputs and {len(RECIPES)} recipe modes in both styles.", flush=True)


def comparisons(confirm):
    for n in ("bootstrap", "bulma", "fontawesome", "large", "lookup_64", "lookup_1024", "swap", "rotate"):
        modes = RECIPES[1:] if n in ("bootstrap", "bulma") else ("reuse",)
        for mode in reversed(modes) if confirm else modes:
            yield mode, n, (RECIPE, "base"), (RECIPE, mode)
        yield "vs_freeze", n, (PREVIOUS, "direct"), (RECIPE, "reuse")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        confirm = os.getenv("PARTIAL_CONFIRM") == "1"
        filename = "recipe-confirm.json" if confirm else "recipe.json"
        measure(args, paths, comparisons(confirm), filename, timed)
    elif os.getenv("PARTIAL_PROCESS") == "1":
        engines = {"stock": (BUILD / "framework-stock", "compile"), "previous": (PREVIOUS, "direct"),
                   "adaptive": (BIN, "adaptive"), "base": (RECIPE, "base"), "reuse": (RECIPE, "reuse")}
        measure_processes(args, paths, engines, ("bootstrap", "bulma", "fontawesome", "large",
                          "branch", "lookup_1024", "swap", "rotate"), "recipe")
    else:
        check(paths)
