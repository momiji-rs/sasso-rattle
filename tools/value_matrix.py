"""Check native versus specialized arithmetic, including variable shadowing."""
import hashlib
import json
import re
from pathlib import Path
import subprocess as sp
import tempfile

from value_bench import BUILD, ROOT, BASE, ENGINES, STOCK, compare, fixtures, probes, run

VALUES = ["0", "-0", "0.025", "-2.5", "13", "-13", "1.00000000001", "1e12",
          "-1e12", "0.1", "-0.1", "7.1", "-0.025", "0.3", "0.7", "-2.3"]
OPS = ["+", "-", "*", "%", "<", "<=", ">", ">=", "==", "!="]


def exercise(root):
    path = root / "numeric.scss"
    program = ["$x: 12px; $y: 3em;", "@mixin pair($x, $y) {"]
    for i, op in enumerate(OPS):
        program.append(f"  p{i}: $x {op} $y;")
    program.append("}")
    for i, a in enumerate(VALUES):
        for j, b in enumerate(VALUES):
            program.append(f".p{i}-{j} {{ @include pair({a}, {b}); }}")
    program.append(".after { width: $x + 2px; margin: $y * 2; }")
    path.write_text("\n".join(program))
    styles, = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", path]))
    report = {"operators": OPS, "values": VALUES, "styles": {}}
    for mode, expected in zip(("compile", "compile-c"), styles, strict=True):
        reference, diagnostics = run(STOCK, path, mode)
        fixed, _ = run(BUILD / "value-remainder", path, mode)
        compare(path, "Dart Sass with remainder patch", expected.encode(), fixed)
        report["styles"][mode] = {"dart_sass": hashlib.sha256(fixed).hexdigest(),
                                   "stock": hashlib.sha256(reference).hexdigest()}
        for engine, binary in {"base": BASE, **ENGINES}.items():
            css, log = run(binary, path, mode)
            compare(path, engine, reference, css)
            compare(path, engine + " stderr", diagnostics, log)
        if mode == "compile":
            differences = []
            def blocks(css):
                return re.findall(r"\.p(\d+)-(\d+) \{([^}]+)\}", css.decode())
            for (i, j, before), (u, v, after) in zip(blocks(reference), blocks(fixed), strict=True):
                assert (i, j) == (u, v)
                for line, new in zip(before.splitlines(), after.splitlines(), strict=True):
                    if line != new:
                        assert line.startswith("  p3: ") and new.startswith("  p3: ")
                        differences.append({"lhs": VALUES[int(i)], "rhs": VALUES[int(j)],
                                            "stock": line[6:-1], "dart_sass": new[6:-1]})
            report["modulo_differences"] = differences
            hits = probes(path, reference)["numeric.unitless"]
            if hits != len(VALUES)**2 * 8:
                raise SystemExit(f"Unexpected number of direct operations: {hits}")
    report["direct"] = hits
    (BUILD / "value-matrix.json").write_text(json.dumps(report, indent=2) + "\n")
    print(len(differences), "stock modulo differences. The isolated correction matches both Dart Sass styles.")
    print(f"Verified {len(VALUES)**2 * len(OPS)} operations in both styles, {hits} direct.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    with tempfile.TemporaryDirectory(dir=BUILD) as temp:
        exercise(Path(temp))

    paths = fixtures()
    paths.update(value_guards=ROOT / "values/guards.scss", indirect=ROOT / "values/indirect.scss")
    for path in paths.values():
        for mode in ("compile", "compile-c"):
            css, stderr = run(STOCK, path, mode)
            fixed, log = run(BUILD / "value-remainder", path, mode)
            compare(path, "other CSS", css, fixed)
            compare(path, "other diagnostics", stderr, log)
    print(f"Unchanged outputs on {len(paths)} other inputs in both styles.")
