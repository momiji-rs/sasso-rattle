"""Change one dependency at a time in repeated expressions."""
from storage_bench import BUILD, ROOT, inputs as previous

CASES = ("bootstrap", "bulma", "fontawesome", "large", "units", "formula", "branch",
         "varying", "lookup_64", "lookup_1024", "rotate", "partial_guards")


def inputs():
    paths = previous()
    paths["partial_guards"] = ROOT / "partial/guards.scss"
    for name in ("formula", "branch", "varying"):
        path = BUILD / f"partial-{name}.scss"
        x = "$i" if name == "varying" else "$scale"
        expr = f"math.pow({x} + 1, 2) + math.sqrt(81) * math.div(40, 5)"
        body = (f"@if {expr} > 50 and $scale == 3 {{ $sum: $sum + 1; }}"
                if name == "branch" else f"$sum: $sum + ({expr});")
        path.write_text(f"""@use "sass:math";
$sum: 0;
$scale: 3;
@for $i from 1 through 4096 {{
  {body}
}}
.summary {{ total: $sum; }}
""")
        paths[name] = path
    for name, size in (("lookup_64", 64), ("lookup_1024", 1024), ("rotate", 1024)):
        path = BUILD / f"partial-{name}.scss"
        table = ", ".join(f"k{i}: {i}" for i in range(size))
        key = f"k{size - 1}" if name != "rotate" else "k#{$i % 1024}"
        path.write_text(f"""@use "sass:map";
$table: ({table});
$sum: 0;
@for $i from 1 through 2048 {{
  $sum: $sum + map.get($table, {key});
}}
.summary {{ total: $sum; }}
""")
        paths[name] = path
    paths["shadow"] = ROOT / "partial/shadow.scss"
    path = BUILD / "partial-swap.scss"
    path.write_text(paths["lookup_64"].read_text().replace(
        "  $sum:", "  @if $i % 128 == 1 { $table: map.set($table, k63, $i); }\n  $sum:"))
    paths["swap"] = path
    return paths
