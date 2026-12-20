"""Exercise unit changes, fallbacks, repeated defaults, and both cache limits."""
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from units_bench import BIN, BUILD, STOCK, compare, observe, run, save, verify
from writeidx_sequences import digest


def sources():
    # Keep all pairs at a single call site so each invocation rebinds the
    # same program. The SCSS module is the pinned npm install.
    decimal = '@use "../frameworks/node_modules/bootstrap/scss/functions" as f;\n'
    for i, (n, d, u, digits) in enumerate(product(
            ("-1.375", "0", "0.875", "4.125"), ("0.06250000000000001", "3", "7"),
            ("rem", "px", "em", "%"), (0, 3, 10))):
        decimal += f".r-{i} {{ n: f.divide({n}{u}, {d}{u}, {digits}); }}\n"
    yield "units", decimal
    yield "capacity", """@function walk($x, $step) {
  $sum: 0;
  @while $x >= $step {
    $x: $x - $step;
    $sum: $sum + 1;
  }
  @return ($x, $sum);
}
@function affine($input, $scale: 3, $offset: 7) {
  $product: $input * $scale;
  @return $product + $offset;
}
@for $i from 1 through 300 {
  .x-#{$i} { a: affine($i); b: affine($i, 3, 7); }
}
@for $i from 1 through 48 {
  .y-#{$i} { v: walk($i * 1rem, 3rem); }
}
.after {
  one: walk(1px, 3px);
  two: walk(48px, 3px);
  three: walk(1in, 12px);
  first: affine(1);
  last: affine(300);
}
"""
    yield "fuel", """@function count($n, $step) {
  $x: 0;
  @while $n > 0 {
    $x: $x + 1;
    $n: $n - $step;
  }
  @return $x;
}
.a { big: count(25001px, 1px); small: count(5px, 1px); }
"""
    yield "flow", """@use "sass:meta";
@function keep($x, $scale, $choose) {
  $k: 2;
  @while $k > 0 {
    @if $k >= $choose { $x: $x * $scale; }
    $k: $k - 1;
  }
  @return $x;
}
@function tagged($a, $b) {
  $k: 1;
  @while $k > 0 {
    $a: $a + $b;
    $k: $k - 1;
  }
  @return $a;
}
.a {
  length: keep(2em, 2, 1);
  shifted: keep(2, 2em, 2);
  bare: keep(2, 2, 2);
  square: meta.inspect(keep(2px, 2px, 2));
  skip: keep(2rem, 1s, 3);
  add: tagged(4px, 6px);
  change: tagged(4, 6px);
  mixed: tagged(4px, 1in);
}
"""


def check(folder):
    paths = {}
    for name, source in sources():
        path = paths[name] = folder / f"{name}.scss"
        path.write_text(source)
    verify(paths, {})
    results = {}
    for name, path in paths.items():
        data = results[name] = dict(source=digest(path.read_bytes()))
        for style, suffix in (("expanded", ""), ("compressed", "-c")):
            css, log = run(STOCK, path, "compile" + suffix)
            for key, binary in BIN.items():
                actual, stderr = run(binary, path, "stream" + suffix)
                compare(path, key, css, actual)
                compare(path, key + " stderr", log, stderr)
            counters = observe("both", path, "stream" + suffix, (css, log))
            data[style] = dict(css=digest(css), counts={k: v for k, v in counters.items() if k != "divide"})
            print(name, style, counters.get("attempt"), counters.get("tags"), counters.get("reuse"))
    save("matrix", results)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    with TemporaryDirectory(dir=BUILD) as tmp:
        check(Path(tmp))
