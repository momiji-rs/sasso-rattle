"""Control which arguments are lexical reads and how much of a map is visited."""
from partial_cases import BUILD, ROOT, inputs as previous


def inputs():
    paths = previous()
    for n in ("guards", "shadow"):
        paths["intrinsic_" + n] = ROOT / f"intrinsic/{n}.scss"
    for name, expr in (("tones", "hsl($h, $s, $l)"),
                       ("computed", "hsl($h + 5, $s, $l)"),
                       ("ratios", "math.div(($i + 0.05), ($h + 0.05))")):
        path = BUILD / f"intrinsic-{name}.scss"
        path.write_text(f"""@use "sass:math";
$h: 223;
$s: 42%;
$result: null;
@for $i from 1 through 4096 {{
  $l: ($i % 100) * 1%;
  $result: {expr};
}}
.summary {{ value: $result; }}
""")
        paths[name] = path
    for name, size, key in (("tiny", 10, "k0"), ("first", 1024, "k0"),
                            ("last", 1024, "k1023"), ("changing_key", 1024, "k#{$i % 1024}")):
        path = BUILD / f"intrinsic-{name}.scss"
        table = ", ".join(f"k{i}: {i}" for i in range(size))
        path.write_text(f"""@use "sass:map";
@use "sass:list";
$table: ({table});
$total: 0;
@for $i from 1 through 1024 {{
  $key: {key};
  $total: $total + list.index(map.keys($table), $key);
}}
.summary {{ total: $total; }}
""")
        paths[name] = path
    return paths
