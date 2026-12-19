"""Test a shared directory for reads and writes across different AST sites."""
import json
import os

from binding_bench import (BIN, BUILD, INDEX, STOCK, arguments, check, compare, inputs as previous,
                           measure, measure_processes, probes, run, sample_cpu, timed)

DIRECTORY = BUILD / "directory-run"
MODES = ("lazy", "bind", "write", "expand")
CASES = ("bootstrap", "bulma", "fontawesome", "shallow", "depth64", "outer_write",
         "churn", "collision", "width33", "width64", "width65")
ENGINES = {"stock": (STOCK, "compile"), "previous": (INDEX, "index"), "bucket": (BIN, "bucket"),
           "base": (DIRECTORY, "lazy"), "expand": (DIRECTORY, "expand")}


def inputs():
    paths = previous()
    # Keep all reads identical and change just the scope owning the assignment.
    src = paths["depth64"].read_text().replace("$sum: 0;", "")
    target = BUILD / "binding-outer-write.scss"
    target.write_text(src.replace("@mixin read() {", "@mixin read() { $sum: 0;"))
    paths["outer_write"] = target
    for width in (64, 65):
        extra = "".join(f"$v{i}: {i};\n" for i in range(28, width - 4))
        target = BUILD / f"binding-width{width}.scss"
        target.write_text(paths["width32"].read_text().replace("$aaa: 2;", extra + "$aaa: 2;"))
        paths[f"width{width}"] = target
    return paths


def verify(paths):
    check(paths)
    rows = {}
    for name, path in paths.items():
        for suffix in ("", "-c"):
            css, log = run(STOCK, path, "compile" + suffix)
            for mode in MODES:
                out, stderr = run(DIRECTORY, path, mode + suffix)
                compare(path, mode, css, out)
                compare(path, mode + " stderr", log, stderr)
            if not suffix and name in (*CASES, "binding_guards"):
                rows[name] = {m: probes(path, DIRECTORY, "audit-" + m, css) for m in MODES}
                print(name, {m: sum(v for k, v in row.items() if k.startswith("directory.direct/"))
                             for m, row in rows[name].items()}, flush=True)
    assert rows["outer_write"]["expand"]["directory.write/66"] == 2048
    assert rows["width64"]["expand"]["directory.direct/10"] == 8192
    assert rows["width65"]["expand"]["directory.table/10"] == 8192
    (BUILD / "directory-counts.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(f"Checked {len(paths)} inputs and {len(MODES)} directory modes in both styles.")


def comparisons(confirm):
    for name in CASES:
        modes = ("bind", "write", "expand") if name in ("bootstrap", "bulma", "outer_write") else ("expand",)
        for mode in reversed(modes) if confirm else modes:
            yield mode, name, (DIRECTORY, "lazy"), (DIRECTORY, mode)
        if name in ("bootstrap", "bulma", "outer_write", "churn", "width33"):
            yield "vs_bucket", name, (BIN, "bucket"), (DIRECTORY, "expand")
        yield "vs_index", name, (INDEX, "index"), (DIRECTORY, "expand")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        confirm = os.getenv("BINDING_CONFIRM") == "1"
        filename = "directory-confirm.json" if confirm else "directory.json"
        measure(args, paths, comparisons(confirm), filename, timed)
    elif os.getenv("BINDING_PROCESS") == "1":
        measure_processes(args, paths, ENGINES, CASES, "directory")
    elif os.getenv("BINDING_CPU") == "1":
        sample_cpu(args, paths, ENGINES, ("bootstrap", "bulma", "depth64", "outer_write", "width33"), "directory")
    else:
        verify(paths)
