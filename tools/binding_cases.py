"""Vary the distance, width and stability of local lexical bindings."""
from positions_bench import BUILD, inputs as previous
from prepare import ROOT

CASES = {"shallow": (0, 4, ""), "depth8": (8, 4, ""), "depth64": (64, 4, ""),
         "churn": (64, 4, "pad"), "collision": (64, 4, "abc"),
         "width32": (8, 32, ""), "width33": (8, 33, "")}


def inputs():
    paths = previous()
    paths["binding_guards"] = ROOT / "bindings/guards.scss"
    for name, (depth, width, churn) in CASES.items():
        path = BUILD / f"binding-{name}.scss"
        vars = "".join(f"$v{i}: {i};\n" for i in range(width-4))
        blocks = "".join(f"@if true {{ $local{i}: {i};\n" for i in range(depth))
        body = "$sum: $sum + ($aaa + $bbb) + ($ccc + $ddd);"
        if churn:
            body = f"@if true {{ ${churn}: $i; {body} }}"
        path.write_text(f"""@mixin read() {{
{vars}
$aaa: 2; $bbb: 3; $ccc: 4; $ddd: 5;
{blocks}
$sum: 0;
@for $i from 1 through 2048 {{ {body} }}
.summary {{ value: $sum; }}
{"}" * depth}
}}
@include read();
""")
        paths[name] = path
    return paths
