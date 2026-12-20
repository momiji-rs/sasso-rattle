"""Cross values, truth tests, side effects, and failures against the live Dart Sass oracle."""
import json
from pathlib import Path
import re
import subprocess as sp
from tempfile import TemporaryDirectory

from segments_maps import mapped
from truth_bench import BIN, BUILD, ROOT, STOCK, compare, run, save, verify
from writeidx_sequences import digest

VALUES = ('false', 'null', 'true', '0', '0px', '""', '"false"', '()', '[]', '(x: 4)', '(1, 2)', 'red')
ERRORS = {
    "condition": "@if $a and $missing { .fail { a: 1; } }",
    "return": "$x: $b or $missing;",
    "left": "$x: $missing and $a;",
    "negation": "@if not $missing { .fail { a: 1; } }",
    "call": "@function bad() { @return $missing; }\n$x: $a and bad();",
    "nested": "@if ($b or $a) and ($b or $missing) { .fail { a: 1; } }",
    "group": "@if (($a and ($b or ($missing)))) { .fail { a: 1; } }",
}


def matrix():
    return '''@use "sass:meta";
$slot: true;
@function change($next) {
  $slot: $next !global;
  @return $slot;
}
$first: $slot and change(false);
$second: $slot or change("changed");
.mutable {
  first: $first;
  second: $second;
  final: $slot;
}
$visits: 0;
@function tick($v) {
  $visits: $visits + 1 !global;
  @return $v;
}
@mixin check($a, $b) {
  $saved: $a;
  $x: $a and tick($b);
  $y: $a or tick($b);
  $flag: false;
  @if ($a and tick($b)) or not $b { $flag: true; }
  .test {
    x: meta.inspect($x);
    y: meta.inspect($y);
    flag: $flag;
    original: meta.inspect($saved);
    visits: $visits;
  }
}
''' + "".join(f"@include check({a}, {b});\n" for a in VALUES for b in VALUES)


def check(folder, source=matrix, errors=ERRORS, binaries=BIN, store=save, columns=None):
    path = folder / "pairs.scss"
    path.write_text(source())
    verify({"pairs": path}, {})
    result = dict(pairs=len(VALUES)**2, source=digest(path.read_bytes()), errors={})
    for style, suffix in (("expanded", ""), ("compressed", "-c")):
        css, stderr = run(STOCK, path, "compile" + suffix)
        for label, binary in binaries.items():
            actual, log = run(binary, path, "stream" + suffix)
            compare(path, label, css, actual)
            compare(path, label + " stderr", stderr, log)
        result[style] = digest(css)
    drivers = [BUILD / b.name.replace("-run", "-maps") for b in binaries.values()]
    for name, expr in errors.items():
        path = folder / f"{name}.scss"
        path.write_text("$a: true; $b: false;\n" + expr + "\n")
        oracle = json.loads(sp.check_output(["node", ROOT / "lists/oracle.cjs", path]))
        assert oracle["version"] == "1.104.1"
        for line, expected in zip(mapped(path, drivers), oracle["errors"], strict=True):
            m = re.match(r'^Err\(Error \{ message: (".*?"), line: (\d+), col: (\d+),', line)
            assert m and [json.loads(m[1]), int(m[2])] == expected[:2], (line, expected)
            if columns and name in columns:
                assert (expected[2], int(m[3])) == columns[name], (line, expected)
                result.setdefault("compiler_columns", {})[name] = int(m[3])
            else:
                assert int(m[3]) == expected[2], (line, expected)
        result["errors"][name] = oracle["errors"]
    store("matrix", result)
    print(result["pairs"], "pairs and", len(errors), "diagnostics checked in both styles",
          result.get("compiler_columns", {}))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    with TemporaryDirectory(dir=BUILD) as tmp:
        check(Path(tmp))
