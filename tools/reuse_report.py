"""Check the reuse captures and print paired speedups and instruction changes."""
import argparse
import json
from math import isclose
from pathlib import Path
from statistics import median


def report(folder):
    def load(name):
        return json.loads((folder / f"reuse{name}.json").read_text())

    spec = load("-spec")
    assert not spec["differences"] and len(spec["engines"]) == 7
    counts = load("-counts")
    for case, record in counts.items():
        profile = record["profile"]
        for label, count in profile.items():
            if label.startswith("visit."):
                key = label[6:]
                same, recent, known = [profile.get(f"{event}.{key}", 0)
                                       for event in ("same", "recent", "known")]
                assert same + recent <= known <= count
        if case in ("bootstrap", "bulma"):
            print(case, record["all"], record["recent"])
    groups = []
    for suffix in ("", "-confirm"):
        capture = load(suffix)
        rows = {}
        for row in capture["measurements"]:
            key = row["case"], row["variant"]
            assert key not in rows and key[0] in counts
            assert len(row["stock_us"]) == len(row["candidate_us"]) == 2 * capture["rounds"]
            speed = median(row["stock_us"]) / median(row["candidate_us"])
            assert isclose(speed, row["speedup"])
            before, after = row["instructions"]
            rows[key] = speed, 100 * (after / before - 1)
        groups.append(rows)
    first, second = groups
    assert first.keys() == second.keys()
    print("Input             Mode             Speedup       Instruction change")
    for case, mode in first:
        a, x = first[case, mode]
        b, y = second[case, mode]
        print(f"{case:17} {mode:13} {a:5.2f} / {b:5.2f}   {x:+6.2f}% / {y:+6.2f}%")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("folder", nargs="?", type=Path, default=Path("results/reuse"))
    report(args.parse_args().folder)
