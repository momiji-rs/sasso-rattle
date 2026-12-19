"""Verify captures and replay the operator fusion measurements."""
from argparse import ArgumentParser
import json
from math import isclose
from pathlib import Path
from statistics import median


def report(folder):
    def load(suffix):
        return json.loads((folder / f"fusion{suffix}.json").read_text())

    overflow = load("-overflow")
    assert overflow["version"] == "1.104.1"
    for name in ("-spec", "-timed-spec"):
        spec = load(name)
        assert all(sum(totals.values()) == spec["cases"] for totals in spec["base"].values())
        changes = {}
        for row in spec["differences"]:
            assert row["kind"] == "overflow" and row["case"] in overflow["results"]
            assert name != "-timed-spec", "Timed build diverged from experiment 23"
            changes.setdefault(row["mode"], {})[row["case"], row["style"]] = (row["old"], row["new"])
        if changes:
            assert set(changes) == set(spec["engines"][1:])
            assert all(row == next(iter(changes.values())) for row in changes.values())
        print(name, spec["cases"], "cases,", len(spec["differences"]), "span differences across all modes")
    counts, shapes = load("-counts"), load("-shapes")
    visits = load("-visits")
    assert counts.keys() == shapes.keys() == visits.keys()
    for case, events in counts.items():
        total = sum(shapes[case].values())
        after = visits[case]["all"]
        assert visits[case]["base"] == total >= after
        assert sum(events.values()) <= total - after
        if not events:
            assert total == after
        if case in ("bootstrap", "bulma", "fontawesome"):
            print(case, total, "->", after, f"visits ({100 * (after / total - 1):+.2f}%),",
                  sum(events.values()), "fusions", events)
    runs = []
    for suffix in ("", "-confirm"):
        data = load(suffix)
        rows = {}
        for row in data["measurements"]:
            key = row["case"], row["variant"]
            assert key not in rows and key[0] in counts
            assert len(row["stock_us"]) == len(row["candidate_us"]) == 2 * data["rounds"]
            speedup = median(row["stock_us"]) / median(row["candidate_us"])
            assert isclose(speedup, row["speedup"])
            a, b = row["instructions"]
            rows[key] = speedup, 100 * (b / a - 1)
        runs.append(rows)
    first, second = runs
    assert first.keys() == second.keys()
    print("Input           Variant        Wall speedup      Instruction change")
    for name, mode in first:
        a, x = first[name, mode]
        b, y = second[name, mode]
        print(f"{name:16} {mode:12} {a:5.2f} / {b:5.2f}    {x:+6.2f}% / {y:+6.2f}%")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=Path("results/fusion"))
    report(parser.parse_args().folder)
