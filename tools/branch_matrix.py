"""Verify comparisons, skipped errors, interpolation and argument evaluation order."""
from pathlib import Path
from tempfile import TemporaryDirectory

from branch_bench import BIN, BUILD, save
from truth_matrix import check, ERRORS as previous, VALUES

ERRORS = previous | {
    "empty": '@if $missing == "" { .fail { a: 1; } }',
    "mixed": '@if $a and (2s > 1px) { .fail { a: 1; } }',
    "ordered": '@if ($missing < $other) or $a { .fail { a: 1; } }',
    "template": '@if $a == "#{$missing}" { .fail { a: 1; } }',
}


def matrix():
    return '''@use "sass:meta";
$trace: "";
@function tick($v, $name) {
  $trace: $trace + $name !global;
  @return $v;
}
@mixin check($x, $y) {
  $trace: "" !global;
  $flag: false;
  @if (($x == "") and tick($y, "a") != '') or (tick($x, "b") == tick($y, "c")) {
    $flag: true;
  }
  .sample {
    same: $x == $y;
    left: $x == '';
    right: $y != "";
    interpolated: $x == "#{tick(null, "d")}";
    flag: $flag;
    order: $trace;
  }
}
''' + "".join(f"@include check({a}, {b});\n" for a in VALUES for b in VALUES)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    with TemporaryDirectory(dir=BUILD) as tmp:
        # Dart Sass 1.104.1 marks 2s. Joined and the candidates mark >.
        check(Path(tmp), matrix, ERRORS, BIN, save, {"mixed": (13, 17)})
