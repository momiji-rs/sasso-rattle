"""Compare dense locals and guarded lexical addresses with experiment 19."""
import json
import os

from binding_cases import BUILD, CASES, inputs
from binding_spec import MODES
from intrinsic_bench import STOCK, arguments, compare, measure, probes, run, timed
from intrinsic_cpu import sample_cpu
from output_process import measure_processes
from positions_bench import INDEX
from storage_bench import verify

BIN = BUILD / "binding-run"
PROFILE = BUILD / "binding-profile"
MATRIX = ("bootstrap", "bulma", "fontawesome", "large", "scope", *CASES)
ENGINES = {"stock": (STOCK, "compile"), "previous": (INDEX, "index"),
           **{m: (BIN, m) for m in ("base", "wide", "epoch", "bucket")}}


def check(paths):
    verify(paths, {})
    rows = {}
    for name, path in paths.items():
        for suffix in ("", "-c"):
            css, log = run(STOCK, path, "compile" + suffix)
            for binary, mode in [(INDEX, "index"), *((BIN, m) for m in MODES)]:
                out, stderr = run(binary, path, mode + suffix)
                compare(path, mode, css, out)
                compare(path, mode + " stderr", log, stderr)
            if not suffix and name in (*MATRIX, "binding_guards"):
                row = {"profile": probes(path, PROFILE, "index", css)}
                for mode in MODES[1:]:
                    row[mode] = probes(path, BIN, "audit-" + mode, css)
                rows[name] = row
                print(name, {m: sum(v for k,v in row[m].items() if k.startswith("resolve.direct/"))
                             for m in ("epoch", "bucket")}, flush=True)
    (BUILD / "binding-counts.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(f"Checked {len(paths)} inputs and {len(MODES)} modes in both styles.")


def comparisons(confirm):
    for name in MATRIX:
        modes = MODES[1:] if name in ("bootstrap", "bulma", "depth64", "width32") else ("bucket",)
        for mode in reversed(modes) if confirm else modes:
            yield mode, name, (BIN, "base"), (BIN, mode)
        if name in ("bootstrap", "bulma", "churn", "collision", "depth64"):
            yield "bucket_vs_epoch", name, (BIN, "epoch"), (BIN, "bucket")
        yield "vs_index", name, (INDEX, "index"), (BIN, "bucket")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        confirm = os.getenv("BINDING_CONFIRM") == "1"
        filename = "binding-confirm.json" if confirm else "binding.json"
        measure(args, paths, comparisons(confirm), filename, timed)
    elif os.getenv("BINDING_PROCESS") == "1":
        measure_processes(args, paths, ENGINES, MATRIX, "binding")
    elif os.getenv("BINDING_CPU") == "1":
        sample_cpu(args, paths, ENGINES, ("bootstrap", "bulma", "depth64", "churn", "width33"), "binding")
    else:
        check(paths)
