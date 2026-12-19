"""Check selector output and mappings, and record the inherited empty-input diagnostic."""
import json
import re
import subprocess as sp
from pathlib import Path
from tempfile import TemporaryDirectory

from finish_bench import BIN, BUILD, ROOT, save
from segments_maps import capture, mapped


def check():
    drivers = [BUILD / (binary.name.removesuffix("-run") + "-maps") for binary in BIN.values()]
    with TemporaryDirectory(dir=BUILD) as tmp:
        report = capture(Path(tmp), BIN, drivers, [ROOT / "finish/mixed.scss"])
    failure = ROOT / "finish/error.scss"
    dart = json.loads(sp.check_output(["node", ROOT / "lists/oracle.cjs", failure]))["errors"]
    observed = []
    for line, expected in zip(mapped(failure, drivers), dart, strict=True):
        match = re.match(r'^Err\(Error \{ message: (".*?"), line: (\d+), col: (\d+),', line)
        assert match
        actual = [json.loads(match[1]), int(match[2]), int(match[3])]
        assert actual == [expected[0].splitlines()[0], *expected[1:]]
        observed.append(actual)
    report["empty_selector"] = dict(dart=dart, observed=observed)
    save("maps", report)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    check()
