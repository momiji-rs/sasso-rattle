"""Cross width limits with collisions, shadowing and nested control flow."""
from itertools import product
import json

from binding_bench import BIN, MODES as READ_MODES
from directory_bench import BUILD, DIRECTORY, INDEX, MODES, compare, run
from storage_bench import STOCK, verify


def cases():
    # aaa and aba land in the same bucket in both drivers. Vary the outer
    # parameter, the nearer shadow and the number of unrelated declarations.
    paths = {}
    for width, var, depth in product((2, 8, 9, 32, 33, 64, 65), ("aaa", "aba", "other"), (1, 3)):
        name = f"shadow-{width}-{var}-{depth}"
        path = BUILD / f"{name}.scss"
        filler = "".join(f"$pad{i}: {i};\n" for i in range(width - 2))
        opens = "".join(f"@if true {{ $extra{i}: {i};\n" for i in range(depth))
        path.write_text(f"""@use "sass:meta";
$global-value: 1;
@mixin sample($aaa, $aba: $aaa + 2) {{
  {filler}
  @for $i from 1 through 3 {{
    {opens}
    before: $aaa $aba;
    @each ${var} in 7, 11 {{
      inside: $aaa $aba;
      $aaa: $aaa + 1;
      $aba: $aba + 2;
      $global_value: $global-value + $i !global;
      changed: $aaa $aba $global-value;
    }}
    after: $aaa $aba meta.variable-exists(other);
    {"}" * depth}
  }}
}}
.a {{ @include sample(100); @include sample(200, 400); }}
""")
        paths[name] = path
    return paths


if __name__ == "__main__":
    paths = cases()
    verify(paths, {})
    engines = [(INDEX, "index"), *((BIN, m) for m in READ_MODES), *((DIRECTORY, m) for m in MODES)]
    for path in paths.values():
        for suffix in ("", "-c"):
            css, log = run(STOCK, path, "compile" + suffix)
            for binary, mode in engines:
                out, stderr = run(binary, path, mode + suffix)
                compare(path, mode, css, out)
                compare(path, mode + " stderr", log, stderr)
    report = dict(oracle="Dart Sass 1.104.1", styles=["expanded", "compressed"],
                  engines=[f"{b.name} {m}" for b, m in engines], matched=list(paths))
    (BUILD / "binding-stress.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"Matched {len(paths)} generated inputs in both styles across {len(engines)} configurations.")
