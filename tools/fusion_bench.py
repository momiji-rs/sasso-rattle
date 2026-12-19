"""Measure fused expressions against the guarded qualified call driver."""
import json
import os
import subprocess as sp

from early_bench import BIN as OLD, BUILD, ROOT, arguments, compare, inputs as previous, measure, probes, run, timed
from fusion_spec import MODES
from storage_bench import STOCK, verify

BIN = BUILD / "fusion-run"
PROFILE = BUILD / "fusion-profile"
PROBES = {
    "leaf": "$x == 96px",
    "type": 'meta.type-of($x) == "number"',
    "predicate": "m.has-key($data, $key) == false",
    "channel": 'c.channel($a, "lightness", $space: hsl) > c.channel($b, "lightness", $space: hsl)',
    "product": "$digit * 10 + m.get($data, $key)",
    "pair": "if(map-has-key($data, key), map-get($data, key), 0)",
}
MATRIX = {
    "bootstrap": ("leaf", "type", "pair", "tests", "all"),
    "bulma": ("leaf", "type", "predicate", "channel", "product", "tests", "all"),
    "fontawesome": ("all",), "large": ("all",), "outer_write": ("all",),
    **{name: (name,) for name in PROBES},
}


def inputs():
    paths = previous()
    for name in ("guards", "shadow", "warnings"):
        paths["fusion_" + name] = ROOT / f"fusion/{name}.scss"
    for name, expr in PROBES.items():
        path = BUILD / f"fusion-{name}.scss"
        path.write_text(f"""@use "sass:map" as m;
@use "sass:color" as c;
@use "sass:meta";
$x: 1in;
$a: #223366;
$b: #a03344;
$data: (key: 9, other: null);
$key: key;
$digit: 4;
$result: null;
@for $i from 1 through 4096 {{
  $result: {expr};
}}
.out {{ value: $result; }}
""")
        paths[name] = path
    return paths


def late_error():
    data = (str(ROOT / "fusion/late-error.scss") + "\n").encode()

    def fail(binary, mode):
        result = sp.run([BUILD / binary, mode], input=data, capture_output=True, check=True)
        lines = result.stdout.splitlines()
        assert len(lines) == 2 and all(line.startswith(b"Err(") for line in lines)
        return result.stdout, result.stderr

    reference = fail("early-spec", "forward")
    for mode in MODES:
        assert fail("fusion-spec", mode) == reference


def check(paths):
    verify(paths, {})
    late_error()
    rows = {}
    shapes = {}
    for name, path in paths.items():
        for suffix in ("", "-c"):
            css, log = run(OLD, path, "forward" + suffix)
            stock, stderr = run(STOCK, path, "compile" + suffix)
            compare(path, "experiment 23", stock, css)
            compare(path, "experiment 23 stderr", stderr, log)
            for mode in MODES:
                out, diagnostics = run(BIN, path, mode + suffix)
                compare(path, mode, css, out)
                compare(path, mode + " stderr", log, diagnostics)
            if not suffix and name in (*MATRIX, "fusion_guards", "fusion_shadow"):
                shapes[name] = probes(path, PROFILE, "forward", css)
                rows[name] = probes(path, BIN, "audit-all", css)
                print(name, sum(shapes[name].values()), rows[name], flush=True)
    for name in PROBES:
        assert rows[name]["fused." + name + "/0"] == 4096
    assert "fused.type/0" not in rows["fusion_shadow"]
    assert "fused.pair/0" not in rows["fusion_shadow"]
    for label, data in (("counts", rows), ("shapes", shapes)):
        (BUILD / f"fusion-{label}.json").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
    print(f"Verified {len(paths)} inputs, both styles and {len(MODES)} modes.")


def cases(confirm):
    for name in reversed(MATRIX) if confirm else MATRIX:
        modes = MATRIX[name]
        for mode in reversed(modes) if confirm else modes:
            yield mode, name, (BIN, "base"), (BIN, mode)
        yield "vs_early", name, (OLD, "forward"), (BIN, "all")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        confirm = os.getenv("FUSION_CONFIRM") == "1"
        measure(args, paths, cases(confirm), "fusion-confirm.json" if confirm else "fusion.json", timed)
    else:
        check(paths)
