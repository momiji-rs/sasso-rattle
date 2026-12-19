"""Measure same-unit arithmetic, including unsuccessful checks, against experiment 25."""
import json
import os
import re
import subprocess as sp

from dimensions_spec import VARIANTS
from dispatch_bench import (BUILD, ROOT, STOCK, arguments, compare, inputs as previous, measure,
                            probes, run, timed, verify)

OLD = BUILD / "dispatch-direct-run"
ENGINES = {v: BUILD / f"dimensions-{v}-run" for v in VARIANTS}
LOOPS = {
    "rem_ge": ("3rem", "2rem", "$a >= $b"),
    "rem_sub": ("3rem", "2rem", "$a - $b"),
    "inch_px": ("1in", "96px", "$a >= $b"),
    "compound_ge": ("math.div(10px, 2s)", "math.div(8px, 2s)", "$a >= $b"),
    "scalar_ge": ("3", "2", "$a >= $b"),
    "text_add": ('"hello"', '" world"', "$a + $b"),
}
CASES = ("bootstrap", "bulma", "fontawesome", "large", "outer_write", "cold",
         "variable_units", "miss", *LOOPS)


def inputs():
    paths = previous()
    assert not paths.keys() & {*LOOPS, "dimension_guards"}
    paths["dimension_guards"] = ROOT / "dimensions/guards.scss"
    for name, (left, right, expr) in LOOPS.items():
        path = BUILD / f"dimensions-{name}.scss"
        path.write_text(f"""@use "sass:math";
$a: {left};
$b: {right};
$out: null;
@for $i from 1 through 4096 {{ $out: {expr}; }}
.result {{ value: $out; }}
""")
        paths[name] = path
    return paths


def errors():
    paths = [ROOT / f"dimensions/{n}.scss" for n in ("late-error", "complex-error")]
    data = "".join(f"{p}\n" for p in paths).encode()
    oracle = json.loads(sp.check_output(["node", ROOT / "dimensions/errors.cjs", *paths]))

    def fail(binary):
        proc = sp.run([BUILD / binary, "all"], input=data, capture_output=True, check=True)
        return proc.stdout, proc.stderr

    ref = fail("dispatch-direct-spec")
    assert all(fail(f"dimensions-{v}-spec") == ref for v in VARIANTS)
    lines = ref[0].decode().splitlines()
    assert len(lines) == 2 * len(paths)
    rows = {}
    for index, path in enumerate(paths):
        sides = {}
        for i, style in enumerate(("expanded", "compressed")):
            dart = oracle["errors"][index][i]
            match = re.match(r'^Err\(Error \{ message: "([^"]+)", line: (\d+), col: (\d+),', lines[2*index+i])
            assert match and match[1] == dart[0] and int(match[2]) == dart[1]
            sides[style] = dict(message=match[1], line=dart[1], rust_column=int(match[3]), dart_column=dart[2])
        rows[path.name] = sides
    return dict(version=oracle["version"], cases=rows)


def observe(path, expected):
    rows = {}
    for v in ("base", *VARIANTS):
        events = probes(path, BUILD / f"dimensions-{v}-audit", "all", expected)
        rows[v] = {k: n for k, n in events.items() if k.startswith(("calls.", "numeric.", "same.", "clone."))}
    base = rows["base"]
    for v in VARIANTS:
        row = rows[v]
        hits = sum(n for k, n in row.items() if k.startswith("same."))
        assert row.get("numeric.unitless/2") == base.get("numeric.unitless/2"), path
        assert base["calls.eval/0"] - row["calls.eval/0"] == 2 * hits, path
        assert base.get("calls.coerce/0", 0) - row.get("calls.coerce/0", 0) == hits, path
    return rows


def check(paths):
    verify(paths, {})
    failures = errors()
    rows = {}
    for name, path in paths.items():
        for suffix in ("", "-c"):
            css, log = run(OLD, path, "all" + suffix)
            stock, stderr = run(STOCK, path, "compile" + suffix)
            compare(path, "stock", stock, css)
            compare(path, "stock stderr", stderr, log)
            for v, binary in ENGINES.items():
                out, diagnostics = run(binary, path, "all" + suffix)
                compare(path, v, css, out)
                compare(path, v + " stderr", log, diagnostics)
            if not suffix and name in (*CASES, "dimension_guards", "dispatch_changing"):
                rows[name] = observe(path, css)
                print(name, {k: n for k, n in rows[name]["wide"].items() if k.startswith("same.")}, flush=True)
    for label, data in (("counts", rows), ("errors", failures)):
        (BUILD / f"dimensions-{label}.json").write_text(json.dumps(data, indent=2) + "\n")
    print(f"Verified {len(paths)} inputs and two errors in both styles with all three drivers.")


def cases():
    for name in CASES:
        for v, binary in ENGINES.items():
            yield v, name, (OLD, "all"), (binary, "all")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        confirm = os.getenv("DIMENSIONS_CONFIRM") == "1"
        workloads = list(cases())
        if confirm:
            workloads.reverse()
        measure(args, paths, workloads, "dimensions-confirm.json" if confirm else "dimensions.json", timed)
    else:
        check(paths)
