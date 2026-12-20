"""Exercise short and long reuse distances, returning values and invalidation."""
from pathlib import Path
from tempfile import TemporaryDirectory

from adaptive_bench import BIN, BUILD, STOCK, compare, observe, run, save, verify
from chroma_matrix import sources as previous, digest

WIDTHS = (1, 2, 4, 5, 8, 16, 32, 64, 68, 69, 128, 256)


def sources():
    yield from previous()
    for width in WIDTHS:
        yield f"cycle_{width}", f"""@function component($color) {{ @return red($color); }}
$total: 0;
@for $r from 1 through 4 {{
  @for $i from 0 to {width} {{
    $total: $total + component(rgb($i, 17, 34));
  }}
}}
.value {{ n: $total; }}
"""
    yield "burst", """@function sample($color) { @return green($color); }
.a { a: sample(#123); b: sample(#123); }
@for $i from 0 through 255 {
  .r-#{$i} { n: sample(rgb(8, $i, 2)); }
}
.b { a: sample(#123); b: sample(rgb(8, 255, 2)); }
"""
    yield "returns", """@use "sass:math";
@use "sass:color";
@use "sass:meta";
@function label($c) {
  @if math.round(color.channel($c, "red", $space: rgb)) > 32 { @return "light"; }
  @return dark;
}
@function paint($c, $b) { @return mix($c, $b, 25%); }
@each $i in 1, 2 {
  .r-#{$i} {
    a: meta.inspect(label(#123));
    b: meta.inspect(label(#fff));
    c: paint(#123, #456);
    d: paint(#456, #123);
  }
}
"""
    yield "guard_change", (Path(__file__).resolve().parents[1] / "adaptive/promotion.scss").read_text()
    yield "user_module", """@use "../../adaptive/mock" as color;
@function label($c) {
  @return color.channel($c, "red", $space: rgb);
}
.test { first: label(#123); second: label(#123); }
"""
    yield "conditional", """@function item($c) {
  @if red($c) > 10 { @return "label"; }
  @return $c;
}
@each $c in #000, #123, #000, #123 {
  .sample { n: item($c); }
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
            counts = {}
            for key, binary in BIN.items():
                actual, stderr = run(binary, path, "stream" + suffix)
                compare(path, key, css, actual)
                compare(path, key + " stderr", log, stderr)
                counts[key] = observe(key, path, "stream" + suffix, (css, log))
            data[style] = dict(css=digest(css), warnings=log.count(b"WARNING:"), counts=counts)
        print(name, [sum(r.get("hits", {}).values()) for r in counts.values()], flush=True)
    save("matrix", results)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    with TemporaryDirectory(dir=BUILD) as tmp:
        check(Path(tmp))
