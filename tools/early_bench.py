"""Measure one resolution per call, guarded targets, and inline template arguments."""
import json
import os
import shutil
import subprocess as sp

from early_spec import MODES
from reuse_bench import BIN as OLD, BUILD, ROOT, arguments, compare, inputs as previous, measure, probes, run, timed
from storage_bench import STOCK, verify

BIN = BUILD / "early-run"
MATRIX = {
    "bootstrap": ("inline",), "bulma": MODES[1:], "fontawesome": ("inline",),
    "large": ("single", "builtin", "inline"), "math_calls": ("single", "builtin"),
    "module_calls": ("single", "builtin"), "labels": ("single", "bound", "inline"),
    "label_changes": ("bound", "inline"), "one_shot": ("bound", "inline"),
    "forwarded": ("bound", "forward"), "ratios": ("single", "builtin"),
}


def inputs():
    paths = previous()
    paths["early_guards"] = ROOT / "early/guards.scss"
    folder = BUILD / "early-inputs"
    folder.mkdir(exist_ok=True)
    for file in (ROOT / "early").glob("_*.scss"):
        shutil.copyfile(file, folder / file.name)
    for name, expr in (("math_calls", "m.sqrt($i)"), ("module_calls", "m.div($i, 2)"),
                       ("labels", 'lib.label("brand")'), ("label_changes", "lib.label($s)"),
                       ("forwarded", 'api.str-to-upper-case("button")')):
        path = folder / f"{name}.scss"
        change = '$s: "tag-#{$i}";' if name == "label_changes" else ""
        path.write_text(f"""@use "sass:math" as m;
@use "library" as lib;
@use "exports" as api;
$value: null;
@for $i from 1 through 4096 {{
  {change}
  $value: {expr};
}}
.summary {{ value: $value; }}
""")
        paths[name] = path
    path = folder / "one-shot.scss"
    path.write_text('@use "library" as lib;\n.labels {\n' +
                    "".join(f' p{i}: lib.label("label-{i}");\n' for i in range(1024)) + '}\n')
    paths["one_shot"] = path
    return paths


def count(row, event):
    return sum(n for label, n in row.items() if label.startswith(event + "."))


def check(paths):
    verify(paths, {})
    # The normal timer assumes a successful stylesheet. Compare a late failure
    # with the spec driver so both styles and the exact source span are checked.
    data = (str(ROOT / "early/late-error.scss") + "\n").encode()

    def fail(binary, mode):
        result = sp.run([BUILD / binary, mode], input=data, capture_output=True, check=True)
        lines = result.stdout.splitlines()
        assert len(lines) == 2 and all(line.startswith(b"Err(") for line in lines)
        return result.stdout, result.stderr

    reference = fail("reuse-spec", "all")
    for mode in MODES:
        assert fail("early-spec", mode) == reference
    rows = {}
    forwards = {}
    for name, path in paths.items():
        for suffix in ("", "-c"):
            css, log = run(OLD, path, "all" + suffix)
            stock, stderr = run(STOCK, path, "compile" + suffix)
            compare(path, "experiment 22", stock, css)
            compare(path, "experiment 22 stderr", stderr, log)
            for mode in MODES:
                out, diagnostics = run(BIN, path, mode + suffix)
                compare(path, mode, css, out)
                compare(path, mode + " stderr", log, diagnostics)
            if not suffix and name in (*MATRIX, "early_guards"):
                row = probes(path, BIN, "audit-inline", css)
                rows[name] = row
                forwards[name] = probes(path, BIN, "audit-forward", css)
                print(name, {k: count(row, k) for k in ("builtin-hit", "user-hit", "invalid", "inline")}, flush=True)
    for case in ("math_calls", "module_calls"):
        assert count(rows[case], "builtin-hit") == 4095
    for case in ("labels", "label_changes"):
        assert count(rows[case], "user-hit") == count(rows[case], "inline") == 4095
    assert count(rows["one_shot"], "user-hit") == 0
    assert count(rows["one_shot"], "user-resolve") == 1024
    assert count(rows["forwarded"], "fallback") == 4096
    assert count(rows["early_guards"], "invalid") > 0
    assert count(forwards["forwarded"], "forward-hit") == 4095
    assert count(forwards["early_guards"], "forward-hit") > 0
    data = {"inline": rows, "forward": forwards}
    (BUILD / "early-counts.json").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
    print(f"Verified {len(paths)} inputs, both styles and {len(MODES)} modes.")


def cases(confirm):
    for name in reversed(MATRIX) if confirm else MATRIX:
        modes = MATRIX[name]
        for mode in reversed(modes) if confirm else modes:
            yield mode, name, (BIN, "base"), (BIN, mode)
        yield "vs_reuse", name, (OLD, "all"), (BIN, "forward")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        confirm = os.getenv("EARLY_CONFIRM") == "1"
        measure(args, paths, cases(confirm), "early-confirm.json" if confirm else "early.json", timed)
    else:
        check(paths)
