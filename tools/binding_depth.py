"""Hold four reads and an outer assignment fixed while changing lexical depth."""
import os
from binding_bench import BIN, BUILD, INDEX, STOCK, arguments, compare, measure, run, timed
from binding_spec import MODES as READ_MODES
from directory_bench import DIRECTORY, MODES
from storage_bench import verify

DEPTHS = (0, 1, 2, 4, 8, 16, 32, 64, 128)


def inputs():
    paths = {}
    for depth in DEPTHS:
        path = BUILD / f"binding-sweep-{depth}.scss"
        blocks = "".join(f"@if true {{ $local{i}: {i};\n" for i in range(depth))
        path.write_text(f"""@mixin read() {{
  $sum: 0;
  $aaa: 2; $bbb: 3; $ccc: 4; $ddd: 5;
  {blocks}
  @for $i from 1 through 2048 {{ $sum: $sum + ($aaa + $bbb) + ($ccc + $ddd); }}
  .summary {{ value: $sum; }}
  {"}" * depth}
}}
@include read();
""")
        paths[str(depth)] = path
    return paths


def check(paths):
    verify(paths, {})
    for path in paths.values():
        for suffix in ("", "-c"):
            css, log = run(STOCK, path, "compile" + suffix)
            for binary, mode in [(INDEX, "index"), *((BIN, m) for m in READ_MODES),
                                 *((DIRECTORY, m) for m in MODES)]:
                out, stderr = run(binary, path, mode + suffix)
                compare(path, mode, css, out)
                compare(path, mode + " stderr", log, stderr)
    print(f"Matched {len(paths)} depths in both styles.")


if __name__ == "__main__":
    args = arguments()
    paths = inputs()
    if args.bench:
        confirm = os.getenv("BINDING_CONFIRM") == "1"
        filename = "depth-confirm.json" if confirm else "depth.json"
        pairs = (("vs_index", name, (INDEX, "index"), (DIRECTORY, "expand"))
                 for name in (reversed(paths) if confirm else paths))
        measure(args, paths, pairs, filename, timed)
    else:
        check(paths)
