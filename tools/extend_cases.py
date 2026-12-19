"""Controlled extension graphs and short repeated rules."""
from output_bench import BUILD, ROOT, inputs as previous
from output_matrix import inputs as matrix


def inputs():
    paths = previous()
    paths["extend_guards"] = ROOT / "extend/guards.scss"
    paths["matrix"] = matrix()[0]
    for size in (64, 256, 512, 4096):
        name = f"sparse_{size}"
        path = BUILD / f"{name}.scss"
        rules = f"""@for $i from 1 through {size} {{
  .t-#{{$i}} {{ width: $i * 1px; }}
}}
"""
        registrations = f"""@for $i from 1 through {size} {{
  .e-#{{$i}} {{ @extend .t-#{{$i}}; }}
}}
"""
        path.write_text(rules + registrations)
        paths[name] = path
        if size == 512:
            late = BUILD / "late_512.scss"
            late.write_text(registrations + rules)
            paths["late_512"] = late
    path = BUILD / "chains.scss"
    path.write_text("""@for $i from 1 through 32 {
  .base-#{$i}-0 { x: $i; }
  @for $j from 1 through 6 {
    .base-#{$i}-#{$j} { @extend .base-#{$i}-#{$j - 1}; }
  }
}
""")
    paths["chains"] = path
    path = BUILD / "repeat-selectors.scss"
    path.write_text("""@for $i from 1 through 512 {
  .tile.active:hover { width: $i * 1px; }
}
.card { @extend .tile; }
.panel { @extend .card; }
""")
    paths["repeated"] = path
    return paths
