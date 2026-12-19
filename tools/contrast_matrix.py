"""Cross live Sass values, branch layouts and scope targets in one stylesheet."""
from itertools import product
import json
import subprocess as sp
from contrast_bench import BIN, BUILD, MODES, OLD, ROOT, STOCK, compare, probes, run

CHANNELS = (("lightness", "hsl"), ("red", "rgb"), ("hue", "hsl"))
TARGETS = ("local", "outer", "default", "absent")
NUMBERS = (("3", "1"), ("6px", "2px"), ("5", "5"))
GATES = ("plain", "else", "variable", "other")
SOURCE = '''@use "sass:color" as col;
@use "sass:math" as m;
$bg: #456;
$limit: 1;
'''
LOOP = '''
.case-ID {
  OUTER
  @each $fg in #f00 #456 #fff {
    $a: X;
    $b: Y;
    $flag: false;
    LOCAL
    @if (col.channel($fg, "CHANNEL", $space: SPACE) > col.channel($bg, "CHANNEL", $space: SPACE)) {
      $flag: true;
      $r: m.div(($a + 0), ($b + 0)) MODIFIER;
    } @else {
      $r: m.div(($b + 0), ($a + 0));
    }
    @if CONDITION {
      $tmp: $flag;
      entered: $tmp $r;
      $r: 10;
    } OTHERWISE
    observed: $r $flag;
  }
  FINAL
}
'''


def matrix():
    loops = []
    for (channel, space), target, (x, y), gate in product(CHANNELS, TARGETS, NUMBERS, GATES):
        # The absent flag is branch-local. Avoid reading it outside its scope.
        s = LOOP.replace("ID", str(len(loops))).replace("CHANNEL", channel).replace("SPACE", space)
        s = s.replace("$a: X", "$a: " + x).replace("$b: Y", "$b: " + y)
        s = s.replace("OUTER", "$r: 2;" if target == "outer" else "")
        s = s.replace("FINAL", "final: $r;" if target == "outer" else "")
        s = s.replace("LOCAL", "$r: 0;").replace("MODIFIER", "!default" if target == "default" else "")
        if target == "absent":
            s = s.replace("$flag: false;", "").replace("$tmp: $flag;", "$tmp: true;").replace("$r $flag;", "$r;")
        cond = {"variable": "$r > $limit", "other": "$a > 1"}.get(gate, "$r > 1")
        s = s.replace("CONDITION", cond).replace("OTHERWISE", "@else { missed: $r; }" if gate == "else" else "")
        loops.append(s)
    return SOURCE + "".join(loops), len(loops)


def check():
    path = BUILD / "contrast-matrix.scss"
    source, size = matrix()
    path.write_text(source)
    dart, = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", path]))
    report = {"loops": size, "styles": {}}
    for style, suffix, expected in zip(("expanded", "compressed"), ("", "-c"), dart, strict=True):
        css, log = run(OLD, path, "bounded" + suffix)
        compare(path, "Dart Sass", expected.encode(), css)
        assert run(STOCK, path, "compile" + suffix) == (css, log)
        rows = {}
        for mode in MODES:
            assert run(BIN, path, mode + suffix) == (css, log)
            rows[mode] = probes(path, BUILD / "contrast-profile", mode + suffix, css)
        report["styles"][style] = rows
        print(style, size, "loops", rows["pair"])
    (BUILD / "contrast-matrix.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    check()
