"""Check source locations, evaluation order, and an inherited rest-list difference."""
import json
import re
import subprocess as sp
from pathlib import Path
from tempfile import TemporaryDirectory

from arguments_bench import CHECK, BUILD, ROOT, STOCK, run, save
from segments_maps import capture, mapped


def check():
    drivers = [BUILD / (binary.name.removesuffix("-run") + "-maps") for binary in CHECK.values()]
    fixtures = [ROOT / f"arguments/{name}.scss" for name in ("calls", "guards", "late", "global")]
    # Keep both guard fixtures under distinct filenames in the digest table.
    with TemporaryDirectory(dir=BUILD) as tmp:
        guard = Path(tmp) / "arg-guards.scss"
        guard.write_bytes(fixtures[1].read_bytes())
        fixtures[1] = guard
        report = capture(Path(tmp), CHECK, drivers, fixtures)
    failure = ROOT / "arguments/error.scss"
    dart = json.loads(sp.check_output(["node", ROOT / "lists/oracle.cjs", failure]))["errors"]
    for line, expected in zip(mapped(failure, drivers), dart, strict=True):
        match = re.match(r'^Err\(Error \{ message: (".*?"), line: (\d+), col: (\d+),', line)
        assert match and [json.loads(match[1]), int(match[2]), int(match[3])] == expected
    report["undefined_argument"] = dart
    single = ROOT / "arguments/single.scss"
    oracle, = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", single]))
    rows = []
    for suffix, css in zip(("", "-c"), oracle, strict=True):
        reference = run(STOCK, single, "compile" + suffix)
        assert all(run(binary, single, "stream" + suffix) == reference for binary in CHECK.values())
        assert reference[0] != css.encode()
        rows.append(dict(dart=css, stock=reference[0].decode()))
    report["single_rest"] = rows
    save("maps", report)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    check()
