"""Exercise untrained calls to real library functions and the iteration boundary."""
import json
import subprocess as sp

from function_bench import BIN, BUILD, ROOT, STOCK, MODES, audit, compare, run


def matrix():
    path = BUILD / "function-matrix.scss"
    lines = ['@use "frameworks/node_modules/bootstrap/scss/functions" as bs;',
             '@use "frameworks/node_modules/bulma/sass/utilities/functions" as util;',
             '@function sum($n) { $out: 0; @while $n > 0 { $out: $out + 3; $n: $n - 1; } @return $out; }']
    calls = [f"bs.divide({a}, {b}, {p})" for a in (-25, -1.5, 0, 1.25, 17)
             for b in (-4, -1, 2, 7) for p in (0, 1, 3, 10)]
    calls += ["bs.divide(11px, 3)", "bs.divide(8em, 3em)", "bs.divide(12%, 4)",
              "bs.divide(3, 4)", "bs.divide(7, 2, $precision: 4)"]
    calls += [f"util.powerNumber({x}, {e})" for x in (-3, -0.5, 1, 1.125, 2) for e in range(-5, 6)]
    calls += [f"sum({n})" for n in (0, 1, 9999, 10000, 10001)]
    lines.append(".matrix {")
    lines.extend(f"  x-{i}: {call};" for i, call in enumerate(calls))
    path.write_text("\n".join(lines + ["}"]) + "\n")
    return path, len(calls)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    path, n = matrix()
    styles, = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", path]))
    stats = {"cases": n}
    for suffix, oracle in zip(("", "-c"), styles, strict=True):
        css, log = run(STOCK, path, "compile" + suffix)
        compare(path, "Dart Sass", oracle.encode(), css)
        for mode in MODES:
            actual, diagnostics = run(BIN, path, mode + suffix)
            compare(path, mode, css, actual)
            compare(path, mode + " diagnostics", log, diagnostics)
            if not suffix:
                stats[mode] = audit(path, mode, css)
    assert stats["call"]["call.divide/3"] == 79
    assert stats["call"]["call.powerNumber/2"] == 55
    assert stats["leaf"]["leaf.sum/1"] == 4 and stats["leaf"]["fallback.sum/1"] == 1
    print(stats)
    (BUILD / "function-matrix.json").write_text(json.dumps(stats, indent=2) + "\n")
