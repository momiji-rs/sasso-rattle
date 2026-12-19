"""Verify captures and replay the qualified call measurements."""
from argparse import ArgumentParser
from collections import Counter
import json
from math import isclose
from pathlib import Path
from statistics import median


def report(folder):
    def load(suffix):
        return json.loads((folder / f"early{suffix}.json").read_text())

    spec = load("-spec")
    assert len(spec["engines"]) == 7
    assert all(sum(totals.values()) == spec["cases"] for totals in spec["base"].values())
    assert all(d["kind"] == "overflow" for d in spec["differences"])
    print(spec["cases"], "cases,", len(spec["differences"]), "diagnostic differences")
    counts = load("-counts")
    for case, data in counts["forward"].items():
        events = Counter()
        for label, n in data.items():
            events[label.split(".")[0]] += n
        hits = sum(events[k + "-hit"] for k in ("builtin", "user", "forward"))
        total = hits + events["fallback"] + sum(events[k + "-resolve"] for k in ("builtin", "user", "forward"))
        assert events["invalid"] <= total - hits
        assert events["user-hit"] == sum(n for label, n in counts["inline"][case].items()
                                         if label.startswith("user-hit."))
        print(f"{case:16}  {hits:6} / {total:6} reused")
    runs = []
    for suffix in ("", "-confirm"):
        data = load(suffix)
        rows = {}
        for row in data["measurements"]:
            key = row["case"], row["variant"]
            assert key not in rows and key[0] in counts["forward"]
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
    parser.add_argument("folder", type=Path, nargs="?", default=Path("results/early"))
    report(parser.parse_args().folder)
