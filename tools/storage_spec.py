"""Check all UTF-8 SCSS entries against the prior driver in bounded chunks."""
import json
import re
import subprocess as sp
from pathlib import Path
from tempfile import TemporaryDirectory

from extend_spec import check, suite
from storage_bench import ALL_VARIANTS, BUILD, ROOT

differences = []


def record(mode, name, style, a, b):
    overflow = rb'^Err\(Error \{ message: "Stack Overflow", line: (\d+), col: (\d+),'
    before, after = re.match(overflow, a), re.match(overflow, b)
    row = dict(mode=mode, case=name, style=("expanded", "compressed")[style])
    if before and after:
        row.update(kind="overflow", old=list(map(int, before.groups())), new=list(map(int, after.groups())))
    else:
        row.update(kind="other")
        print(mode, name, style, a[:180], b[:180], flush=True)
    differences.append(row)


def check_all(engines, prefix):
    differences.clear()
    pin, cases = suite(all_scss=True)
    counts = {s: {"ok": 0, "error": 0} for s in ("expanded", "compressed")}
    for start in range(0, len(cases), 512):
        with TemporaryDirectory(dir=BUILD) as tmp:
            chunk = cases[start:start + 512]
            result = check(Path(tmp), chunk, engines, record)
            for style, row in result.items():
                for key, n in row.items():
                    counts[style][key] += n
        print(start + len(chunk), "/", len(cases), flush=True)
    if not cases or any(sum(row.values()) != len(cases) for row in counts.values()):
        raise ValueError(counts)
    report = dict(pin=pin, cases=len(cases), engines=list(engines), base=counts, differences=differences)
    print(len(differences), "differences", counts)
    (BUILD / f"{prefix}-spec.json").write_text(json.dumps(report, indent=2) + "\n")
    known = {f"libsass-todo-issues/issue_{n}" for n in (221260, 221262, 221264, 221292)}
    if any(d["kind"] != "overflow" or d["case"] not in known for d in differences):
        raise SystemExit("Unexpected output or diagnostic differences")
    sources = {c.name: c.input_text for c in cases if c.name in known}
    if set(sources) != known:
        raise ValueError("Missing deep nesting fixtures")
    oracle = json.loads(sp.check_output(["node", ROOT / "storage/overflow.cjs"],
                                       input=json.dumps(sources).encode()))
    print(oracle)
    (BUILD / f"{prefix}-overflow.json").write_text(json.dumps(oracle, indent=2) + "\n")


if __name__ == "__main__":
    engines = {"base": (BUILD / "extend-spec", "direct"),
               **{v: (BUILD / f"storage-{v}-spec", "direct") for v in ALL_VARIANTS}}
    check_all(engines, "storage")
