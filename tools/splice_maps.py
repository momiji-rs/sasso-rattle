"""Check raw string interpolation, quoting, nested writes and late errors."""
import json
from itertools import product
from pathlib import Path
import re
import subprocess as sp
from tempfile import TemporaryDirectory

from segments_maps import capture, mapped
from splice_bench import BIN, BUILD, FIXTURES, ROOT, save


def matrix():
    atoms = ["null", "true", "false", "0px", "-1.25em", "'two words'", "'茶'", "alpha",
             "'a\\a b'", "''", "(one two)", "(one, two)"]
    expressions = ["#{$x}", '"#{$x}"', '"left-#{$x}-right"', '"#{$x}-#{label($x)}-#{$x}"']
    rows = ['@function label($x) { @return "k-#{$x}"; }']
    for i, (atom, expr) in enumerate(product(atoms, expressions)):
        rows.append(f".test-{i} {{ $x: {atom}; content: {expr}; keep: {i}; }}")
    return "\n".join(rows), len(rows) - 1


def check():
    drivers = [BUILD / (binary.name.removesuffix("-run") + "-maps") for binary in BIN.values()]
    fixtures = [ROOT / f"splice/{name}.scss" for name in FIXTURES]
    with TemporaryDirectory(dir=BUILD) as tmp:
        path = Path(tmp) / "strings.scss"
        source, n = matrix()
        path.write_text(source)
        report = capture(Path(tmp), BIN, drivers, [*fixtures, path])
        report["strings"] = n
    for name in ("error", "invalid"):
        failure = ROOT / f"splice/{name}.scss"
        oracle = json.loads(sp.check_output(["node", ROOT / "lists/oracle.cjs", failure]))["errors"]
        observed = []
        for line, expected in zip(mapped(failure, drivers), oracle, strict=True):
            match = re.match(r'^Err\(Error \{ message: (".*?"), line: (\d+), col: (\d+),', line)
            assert match
            actual = [json.loads(match[1]), int(match[2]), int(match[3])]
            assert actual == (expected if name == "error" else [expected[0], 0, 0])
            observed.append(actual)
        report[name] = dict(dart=oracle, observed=observed)
    save("maps", report)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    check()
