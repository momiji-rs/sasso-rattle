"""Check captured lists, transitive calls, warnings and exact color keys."""
from pathlib import Path
from tempfile import TemporaryDirectory

from chroma_bench import BIN, BUILD, STOCK, compare, observe, run, save, verify
from writeidx_sequences import digest


def sources():
    bootstrap = '@import "../frameworks/node_modules/bootstrap/scss/functions";\n'
    before = """.before {
  a: contrast-ratio(#fff, #000);
  b: contrast-ratio(#fff, #000);
  c: luminance(#fff);
}
"""
    after = before.replace(".before", ".after")
    yield "table", bootstrap + before + """
$_luminance-list: set-nth($_luminance-list, 256, 0.25);
""" + after
    yield "helper", bootstrap + before + """
@function divide($a, $b, $p: 10) { @return .125; }
""" + after
    yield "shadow", """@function lookup($color) { @return red($color) + 1; }
.before { a: lookup(#123); b: lookup(#123); }
@function red($x) { @warn "replaced"; @return 42; }
.after { a: lookup(#123); b: lookup(#123); }
"""
    yield "repeated", """$state: 0;
@function seen($color) {
  @return red($color);
}
@function touch($color) {
  $state: $state + 1 !global;
  @warn "evaluating";
  @return $color;
}
.a { a: seen(touch(#123)); b: seen(touch(#123)); c: $state; }
"""
    yield "capacity", """@function component($c) { @return red($c); }
@for $i from 0 through 255 {
  .r-#{$i} { n: component(rgb($i, 3, 4)); }
}
.more {
  over: component(rgb(255, 3, 5));
  again: component(rgb(255, 3, 5));
  first: component(rgb(0, 3, 4));
  last: component(rgb(255, 3, 4));
}
"""
    yield "exact", """@function component($c) { @return red($c); }
.a {
  a: component(#fff);
  b: component(white);
  c: component(#ffffff);
  d: component(#fff);
  e: component(rgb(255, 255, 255, .5));
  f: component(rgb(255, 255, 255, .6));
  g: component(rgb(255, 255, 255, .5));
  h: component($c: #fff);
}
"""
    yield "default", """$counter: 0;
@function next() {
  $counter: $counter + 1 !global;
  @return $counter;
}
@function sample($c, $extra: next()) { @return red($c) + $extra; }
@function f($color) { @return sample($color); }
.a { a: f(#fff); b: f(#fff); c: $counter; }
"""
    yield "order", """@function delta($x, $y) { @return red($x) - red($y); }
.a {
  a: delta(#123, #321);
  b: delta(#321, #123);
  c: delta(#123, #321);
  d: delta(#321, #123);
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
            counters = observe("pairs", path, "stream" + suffix, (css, log))
            data[style] = dict(css=digest(css), warnings=log.count(b"WARNING:"), counts=counters)
            print(name, style, data[style]["warnings"], counters, flush=True)
    save("matrix", results)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    with TemporaryDirectory(dir=BUILD) as tmp:
        check(Path(tmp))
