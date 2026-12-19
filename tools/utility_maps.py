"""Check row-dependent changes, fallback, and errors with and without maps."""
from itertools import product
import json
from pathlib import Path
import re
import subprocess as sp
from tempfile import TemporaryDirectory

from segments_maps import capture, mapped
from utility_bench import BIN, BUILD, FIXTURES, ROOT, save


def matrix():
    cases = []
    for mark, flag, change in product(('""', '"--en"', 'plain', '"茶"'),
                                      ("true", "false", "null", "0"), (1, 3, 6)):
        cases.append(f""".test-{len(cases)} {{
  $s: {mark};
  $opts: (flag: {flag}, mode: "", tag: before);
  @each $i in 1 2 3 4 5 {{
    $mode: map-get($opts, mode);
    $s: if($mode == "" and str-slice($s, 1, 1) == "-", str-slice($s, 2), $s);
    $key: $i;
    @if map-get($opts, flag) {{ $key: -$key; }}
    $tag: map-get($opts, tag);
    row: $s $key $tag;
    $tag: stale;
    @if $i == {change} {{ $opts: (flag: false, mode: after, tag: after); }}
  }}
}}""")
    return "\n".join(cases), len(cases)


def check():
    names = [b.name.removesuffix("-run") for b in BIN.values()]
    drivers = [BUILD / f"{name}-maps" for name in names]
    fixtures = [ROOT / f"utility/{name}.scss" for name in FIXTURES]
    with TemporaryDirectory(dir=BUILD) as tmp:
        path = Path(tmp) / "rows.scss"
        source, n = matrix()
        path.write_text(source)
        report = capture(Path(tmp), BIN, drivers, [*fixtures, path])
        report["rows"] = n
    for file in ("utility/error.scss", "licm/error.scss"):
        failure = ROOT / file
        oracle = json.loads(sp.check_output(["node", ROOT / "lists/oracle.cjs", failure]))["errors"]
        results = {"mapped": mapped(failure, drivers)}
        for name in names:
            p = sp.run([BUILD / f"{name}-timed", "stream"], input=f"{failure}\n",
                       text=True, check=True, capture_output=True)
            results[name] = p.stdout.splitlines()
        for label, lines in results.items():
            errors = []
            for line in lines:
                match = re.match(r'^Err\(Error \{ message: (".*?"), line: (\d+), col: (\d+),', line)
                assert match, line
                errors.append([json.loads(match[1]), int(match[2]), int(match[3])])
            assert errors == oracle, (file, label, errors, oracle)
            results[label] = errors
        report[file] = dict(dart=oracle, observed=results)
    save("maps", report)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    check()
