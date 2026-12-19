"""Cross three channel choices, two functions, four mutations and three thresholds."""
from itertools import product
import json
import subprocess as sp
from pathlib import Path
from tempfile import TemporaryDirectory
from scan_bench import BIN, BUILD, MODES, OLD, ROOT, STOCK, compare, probes, run

CHANGES = ("", "$h: 310deg; $s: 32%;", "$background: #dfc; $base: 0.6;",
           "$shades: (x: 35%, y: 65%, z: 85%);")
CHANNELS = (("lightness", "hsl"), ("saturation", "hsl"), ("red", "rgb"))


def source():
    text = (ROOT / "scan/work.scss").read_text()
    head, body = text.split("$shades: ", 1)
    body = ("$shades: " + body).replace("PALETTE", "x: 12%, y: 44%, z: 88%")
    body = ".test {\n" + body.replace(".test {", "")
    body = body.replace("BATCHES", "5").replace("    @each", "    @if $i == 3 { CHANGE }\n    @each")
    body = body.replace("$hits: $hits + 1;", "$hits: $hits + 1; tuple: $key $item $fg $light $value $ratio;")
    blocks = []
    for (channel, space), function, change, limit in product(
            CHANNELS, ("measure", "alternative"), CHANGES, ("0", "1.73", "25")):
        blocks.append(body.replace("CHANGE", change).replace("FUNCTION", function)
                      .replace("LIMIT", limit).replace('"lightness"', f'"{channel}"')
                      .replace("$space: hsl", "$space: " + space)
                      .replace(".test", f".case-{len(blocks)}"))
    return head + "\n".join(blocks), len(blocks)


def check(folder):
    (folder / "_score.scss").write_bytes((ROOT / "scan/_score.scss").read_bytes())
    src, size = source()
    path = folder / "matrix.scss"
    path.write_text(src)
    dart, = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", path]))
    result = dict(combinations=size, styles={})
    for suffix, style, expected in zip(("", "-c"), ("expanded", "compressed"), dart, strict=True):
        css, log = run(OLD, path, "all" + suffix)
        compare(path, "Dart Sass", expected.encode(), css)
        assert run(STOCK, path, "compile" + suffix) == (css, log)
        rows = {}
        for mode in MODES:
            assert run(BIN, path, mode + suffix) == (css, log)
            rows[mode] = probes(path, BUILD / "scan-profile", mode + suffix, css)
        result["styles"][style] = rows
        print(style, size, "combinations", rows["rows"])
    (BUILD / "scan-matrix.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    with TemporaryDirectory(dir=BUILD) as tmp:
        check(Path(tmp))
