"""Cross-check a fixed grid of loop bounds, predicates, units and lexical environments."""
import json
from itertools import product
import subprocess as sp

from vm_bench import BUILD, ROOT, STOCK, ENGINES, compare, counters, output


def generate():
    yield "$global-count: 11;"
    for i, (start, op, step, delta) in enumerate(product(
        (0, 1, 4, 9), ("<", ">", "<=", ">="), (1, 2), ("0.25", "2px", "3")
    )):
        # Call each body twice with different values to exercise cached reads.
        yield f"""
@function case-{i}($n, $acc, $delta) {{
  @while $n > 0 {{
    $j: 3;
    @while $j > 0 {{
      @if $n {op} 3 and $j >= 2 {{
        $acc: $acc + $j * $delta;
      }}
      $j: $j - 1;
    }}
    $n: $n - {step};
  }}
  @return $acc;
}}
.check-{i} {{
  a: case-{i}({start}, 1, {delta});
  b: case-{i}({start + 2}, $global-count, {delta});
}}"""
    # Changing a global, a branch-local declaration and a non-local read
    # force the outer region back to the stock evaluator.
    yield """
@function indirect($n) {
  @while $n > 0 {
    $global-count: $global-count + 1 !global;
    @if $n > 2 { $local: $n + 2; }
    $n: $n - 1;
  }
  @return $global-count;
}
.final { count: indirect(3); after: $global-count; }
"""


if __name__ == "__main__":
    path = BUILD / "vm-matrix.scss"
    path.write_text("\n".join(generate()))
    oracle, = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", path]))
    for mode, css in zip(("compile", "compile-c"), oracle, strict=True):
        for name, binary in {"stock": STOCK, **ENGINES}.items():
            compare(path, name, css.encode(), output(binary, mode, path))
    counts = counters("registers-counts", path, oracle[0].encode(), ("attempts", "lowered", "completed"))
    if counts["completed"] < 128 or counts["attempts"] <= counts["completed"]:
        raise SystemExit(counts)
    print(f"All four variants and stock matched Dart Sass on the 96-case grid in both styles. {counts}")
