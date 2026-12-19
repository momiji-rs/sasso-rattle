"""Inputs for the Rust runtime experiments. Never modify the pinned corpus."""
from prepare import BUILD

ROOT = BUILD / "runtime-inputs"
LARGE = BUILD / "eval-inputs/generated/large.scss"
GATE = BUILD / "eval-inputs/gate"


def inputs():
    ROOT.mkdir(exist_ok=True)
    paths = {}
    def add(name, source):
        path = ROOT / (name + ".scss")
        path.write_text(source)
        paths[name] = path

    icons = (GATE / "large_map_literal.scss").read_text().split("\n@if ")[0]
    add("icon_reads", icons + """
$total: 0;
@each $key, $n in $icons {
  $total: $total + map.get($icons, $key);
}
.result { value: $total; }
""")
    add("icon_equality", icons + """
$other: map.set($icons, "icon-1", 1);
.result { value: $icons == $other; }
""")
    for n in (32, 64, 512, 2048, 8192):
        pairs = ", ".join(f'"token-{i}": {i}' for i in range(n))
        prefix = '@use "sass:map";\n$tokens: (' + pairs + ');\n'
        add(f"get_{n}", prefix + """
$total: 0;
@each $key, $value in $tokens {
  $total: $total + map.get($tokens, $key);
}
.summary { total: $total; }
""")
        if n in (64, 512):
            add(f"mutate_{n}", prefix + """
@function warm($m) {
  $sum: 0;
  @for $i from 0 to 16 {
    $sum: $sum + map.get($m, token-#{$i});
  }
  @return $sum;
}
$sum: warm($tokens);
$nested: (a: $tokens, b: (c: $tokens));
$removed: map.deep-remove($nested, b, c, "token-1");
$copy: map.remove($tokens, token-0, "token-5");
$changed: map.merge($tokens, (token-2: 100, "added": 111));
$changed-sum: warm($changed);
$updated: map.set($changed, "token-2", 200);
$mix: map.merge($tokens, (1in: unit, blue: color, false: flag, "紅葉": leaf));
.test {
  before: $sum map.get($tokens, token-1) map.get($tokens, token-2);
  after: $changed-sum map.get($changed, token-2) map.get($updated, token-2) map.get($changed, added);
  removed: map.has-key($copy, token-0) map.get($copy, token-7);
  nested: map.has-key($removed, b, c, token-1) map.get($nested, b, c, token-1);
  mixed: warm($mix) map.get($mix, 96px) map.get($mix, #00f) map.get($mix, false) map.get($mix, 紅葉);
  absent: map.has-key($mix, missing);
}
""")
    scope = (BUILD.parent / "evalbench/cases/scope.scss").read_text()
    for n in (5, 128, 512):
        add(f"scope_{n}", scope.replace("subtotal($i, 31)", f"subtotal($i, {n})"))
    add("overflow", scope.replace("$sum: 0;", "$sum: 2147483640;"))
    add("fraction", scope.replace("$bias: 7;", "$bias: 0.5;"))
    add("descending", scope.replace("from 1 through $n", "from $n through 1"))
    add("exclusive", scope.replace("from 1 through $n", "from 0 to $n"))
    add("negative", scope.replace("from 1 through $n", "from -2 through $n"))
    add("units", scope.replace("$sum: 0;", "$sum: 0px;").replace("subtotal($i, 31)", "subtotal($i * 1px, 31)"))
    add("triangular", """@function triangle($n) {
  $s: 0;
  @for $i from 1 through $n { $s: $s + $i; }
  @return $s;
}
.a { x: triangle(4096); y: triangle(12); }
""")
    add("global", """$s: 0;
@function f($n) {
  $s: 1 !global;
  @for $i from 1 through $n { $s: $s + $i !global; }
  @return $s;
}
.a { x: f(10); y: $s; }
""")
    # Change palette cardinality without changing the component recipe.
    source = LARGE.read_text()
    head, rest = source.split(": (\n", 1)
    _, tail = rest.split("\n);", 1)
    for colors in (1, 4, 64, 400):
        rows = "".join(f'  ("token{i}", #{(i % colors) * 39013:06x}),\n' for i in range(400))
        add(f"palette_{colors}", head + ": (\n" + rows + ");" + tail)
    rows = "".join(f'  ("badge{i}", #{(i % 8) * 923151:06x}),\n' for i in range(320))
    add("badges", "$tokens: (\n" + rows + """);
@each $key, $color in $tokens {
  .badge-#{$key} {
    background: $color;
    &:focus { outline: 2px solid $color; }
  }
}
""")
    return paths
