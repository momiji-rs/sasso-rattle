"""Exercise cache capacity, source argument effects, spelling and call context."""
import json
import subprocess as sp

from builtin_bench import BUILD, ROOT, ENGINES, STOCK, compare, counts, run

PREAMBLE = """
@use "sass:color" as c;
$counter: 0;
@function next-color() {
  $counter: $counter + 1 !global;
  @return #123456;
}
@function signal($c) {
  @warn "evaluated";
  @return c.channel($c, "red", $space: rgb);
}
@function read-red($c) { @return c.channel($c, "red", $space: rgb); }
@function keep($c) { @return $c; }
@function samples($c) { @return c.channel($c, "blue", $space: rgb); }
@function signature($c) { @return c.channel($c, "alpha"); }
.check {
  seen: read-red(next-color()) read-red(next-color());
  n: $counter;
  warnings: signal(#123456) signal(#123456);
  passthrough: keep(#113355) keep(#113355);
  alpha: signature(#abc) signature(#aabbcc) signature(#abcf) signature(#abc);
}
"""


def matrix():
    # Two sweeps of 257 distinct keys in the same order. Only the first
    # 256 are retained. The blue channel varies between adjacent keys.
    colors = [f"#{i:06x}" for i in range(257)]
    rows = " ".join(f"samples({color})" for color in colors * 2)
    return PREAMBLE + ".sweep { values: " + rows + "; }\n"


if __name__ == "__main__":
    path = BUILD / "builtin-matrix.scss"
    path.write_text(matrix())
    oracle, = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", path]))
    for mode, css in zip(("compile", "compile-c"), oracle, strict=True):
        reference, warnings = run(STOCK, path, mode)
        compare(path, "Dart Sass", css.encode(), reference)
        if warnings.count(b"WARNING: evaluated") != 2:
            raise SystemExit(warnings)
        for name, binary in ENGINES.items():
            actual, stderr = run(binary, path, mode)
            compare(path, name, reference, actual)
            compare(path, name + " diagnostics", warnings, stderr)
    observed = counts(path, oracle[0].encode())
    for engine in ("memo", "both", "hybrid"):
        hits = {k: v for k, v in observed[engine].items() if k.startswith("hit.")}
        # The pinned parser canonicalizes opaque four-digit #abcf to #aabbcc.
        # That pair shares an input representation. The two #abc reads also match.
        if hits != {"hit.read-red/1": 1, "hit.samples/1": 256, "hit.signature/1": 2}:
            raise SystemExit(f"{engine} unexpected reuse {hits}")
    print("Matched both styles, warnings, caller effects and the 256-entry limit.")
