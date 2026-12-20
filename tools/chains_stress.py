"""Force collisions, nested calls, content re-entry and a small generation limit."""
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from chains_bench import BIN, BUILD, STOCK, compare, run, save, verify
from writeidx_sequences import digest


def source(width, depth, collision):
    # Same first byte, last byte and length mean identical name buckets.
    param = "a01z" if collision else "delta"
    locals_ = "\n".join(f"$a{i:02d}z: $v + {i};" for i in range(1, width))
    return f"""@use "sass:meta";
$global: 0;
@function nest(${param}, $n) {{
  $global: $global + 1 !global;
  @if $n > 0 {{ @return nest(${param} + 1, $n - 1) + ${param}; }}
  @return ${param};
}}
@mixin consume($a00z) {{ @content($a00z + 1); }}
@mixin run($v) {{
  $a00z: $v;
  {locals_}
  $total: 0;
  @for $i from 1 through 12 {{
    $old: $a00z;
    $result: nest($i, {depth});
    $a00z: $a00z + $result;
    @each $a00z in 7, 9 {{
      $total: $total + nest($a00z, 1) + $a00z;
    }}
    @include consume($a00z) using ($x) {{
      $total: $total + $x + $old + $a00z;
    }}
    .r-#{{$i}} {{
      current: $a00z;
      last: $a{width-1:02d}z;
      has: meta.variable-exists("total");
      result: $total;
      calls: $global;
    }}
  }}
}}
@include run(4);
"""


def check(folder):
    drivers = {k: BIN[k] for k in ("cold", "joined", "resume")}
    drivers["short"] = BUILD / "chains-short-run"
    paths = {}
    for width, depth, conflict in product((1, 8, 31, 32, 33, 64, 65), (0, 2, 7), (False, True)):
        name = f"w{width}-d{depth}-c{int(conflict)}"
        path = paths[name] = folder / f"{name}.scss"
        path.write_text(source(width, depth, conflict))
    verify(paths, {})
    result = {}
    for name, path in paths.items():
        row = result[name] = dict(source=digest(path.read_bytes()))
        for suffix, style in (("", "expanded"), ("-c", "compressed")):
            css, stderr = run(STOCK, path, "compile" + suffix)
            for label, binary in drivers.items():
                actual, log = run(binary, path, "stream" + suffix)
                compare(path, label, css, actual)
                compare(path, label + " stderr", stderr, log)
            row[style] = digest(css)
    save("stress", result)
    print(len(result), "inputs matched both styles including the short generation range")


if __name__ == "__main__":
    with TemporaryDirectory(dir=BUILD) as tmp:
        check(Path(tmp))
