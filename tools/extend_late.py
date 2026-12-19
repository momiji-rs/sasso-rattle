"""Isolate a contiguous target lookup inside the one-shot path."""
import json
import os
import subprocess as sp

from extend_bench import BUILD, ROOT, STOCK, arguments, compare, inputs, measure, run, timed
from extend_boundary import fixtures

BIN = BUILD / "extend-direct"


def extra(paths):
    for path, _ in fixtures():
        paths[path.stem] = path
    for size in (64, 256, 1024):
        path = BUILD / f"late_{size}.scss"
        path.write_text(paths["late_512"].read_text().replace("through 512", f"through {size}"))
        paths[path.stem] = path
    for name, registrations in {
        "adjacent": ".a { @extend .t; } .b { @extend .t; }",
        "scattered": ".a { @extend .t; } .u { @extend .v !optional; } .b { @extend .t; }",
        "newline": ".a,\n.b { @extend .t; }",
        "pseudo": ":is(.a) { @extend .t; }",
    }.items():
        path = BUILD / f"{name}.scss"
        path.write_text(registrations + "\n.t { x: 1; }\n")
        paths[name] = path


def verify(paths):
    original = set(paths)
    extra(paths)
    new = [name for name in paths if name not in original]
    dart = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", *(paths[n] for n in new)]))
    added = dict(zip(new, dart, strict=True))
    rows = {}
    for name, path in paths.items():
        rows[name] = []
        for i, suffix in enumerate(("", "-c")):
            css, log = run(STOCK, path, "compile" + suffix)
            if name in added:
                compare(path, "Dart Sass", added[name][i].encode(), css)
            for mode in ("base", "both", "direct"):
                out, stderr = run(BIN, path, mode + suffix)
                compare(path, mode, css, out)
                compare(path, mode + " diagnostics", log, stderr)
            out, stderr = run(BIN, path, "audit-direct" + suffix)
            compare(path, "audit", css, out)
            count, = [int(s[7:]) for s in stderr.splitlines() if s.startswith(b"DIRECT ")]
            rows[name].append(count)
    for name, count in {"adjacent": 1, "scattered": 0, "newline": 0, "pseudo": 0,
                        "late_512": 512, "late_1024": 1024, "sparse_512": 0}.items():
        if rows[name] != [count, count]:
            raise ValueError((name, rows[name]))
    (BUILD / "extend-direct-counts.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(f"Verified {len(rows)} inputs in both styles and three modes.", flush=True)


def cases(confirm):
    names = ("bootstrap", "bulma", "extend_heavy", "sparse_512", "late_64", "late_256",
             "late_512", "late_1024")
    for name in reversed(names) if confirm else names:
        yield "direct", name, (BIN, "both"), (BIN, "direct")
        if name in ("late_512", "late_1024"):
            yield "cumulative", name, (BIN, "base"), (BIN, "direct")


if __name__ == "__main__":
    args = arguments()
    paths = inputs()
    if os.getenv("EXTEND_PROCESS") == "1":
        from output_process import measure_processes
        extra(paths)
        engines = {"stock": (STOCK, "compile"), "previous": (BUILD / "output-run", "pair"),
                   **{mode: (BIN, mode) for mode in ("base", "both", "direct")}}
        measure_processes(args, paths, engines, ("late_512", "late_1024"), "extend-direct")
    else:
        verify(paths)
    if args.bench:
        confirm = os.getenv("EXTEND_CONFIRM") == "1"
        filename = "extend-direct-confirm.json" if confirm else "extend-direct.json"
        measure(args, paths, cases(confirm), filename, timed)
