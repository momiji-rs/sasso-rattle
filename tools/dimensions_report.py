"""Verify experiment 26 and reproduce the work and timing comparisons."""
from argparse import ArgumentParser
import json
from math import isclose
from pathlib import Path
from statistics import median

MODES = ("retry", "single", "wide")


def hits(row):
    return sum(n for k, n in row.items() if k.startswith("same."))


def work(cases):
    print("Input          Mode       Hits    Visits     Reads     Clones    Coercions")
    for name, rows in cases.items():
        assert set(rows) == {"base", *MODES}
        base = rows["base"]
        assert hits(base) == 0
        assert hits(rows["retry"]) == hits(rows["single"]) <= hits(rows["wide"])
        for mode, r in rows.items():
            n = hits(r)
            assert base["calls.eval/0"] - r["calls.eval/0"] == 2 * n
            assert base.get("calls.coerce/0", 0) - r.get("calls.coerce/0", 0) == n
            assert base.get("numeric.unitless/2") == r.get("numeric.unitless/2")
            if name in ("variable_units", "rem_ge", "rem_sub"):
                assert n == (0 if mode == "base" else 4096)
            if name in ("inch_px", "compound_ge", "scalar_ge", "text_add"):
                assert n == 0
            if name == "miss":
                assert n == (4096 if mode == "wide" else 0)
            if name in ("bootstrap", "bulma", "inch_px", "rem_ge"):
                print(f"{name:14} {mode:7} {n:7} {r['calls.eval/0']:9} {r['calls.read/0']:9}"
                      f" {r.get('clone.number/0', 0):10} {r.get('calls.coerce/0', 0):10}")


def report(folder):
    def load(suffix):
        return json.loads((folder / f"dimensions{suffix}.json").read_text())

    spec, timed = load("-spec"), load("-timed-spec")
    for key in ("pin", "cases", "engines", "base"):
        assert spec[key] == timed[key]
    assert spec["engines"] == ["base", *MODES]
    for counts in spec["base"].values():
        assert sum(counts.values()) == spec["cases"]
    for s in (spec, timed):
        assert not s["differences"], s["differences"][:1]
    errors = load("-errors")
    assert errors["version"] == "1.104.1" and len(errors["cases"]) == 2
    for name, rows in errors["cases"].items():
        assert rows["expanded"] == rows["compressed"]
        print(name, rows["expanded"])
    print(spec["cases"], "SCSS cases per style, zero differences in both builds")
    cases = load("-counts")
    work(cases)
    totals = [load("-total"), load("-total-confirm")]
    assert list(totals[0]["cases"]) == list(reversed(totals[1]["cases"]))
    assert len(totals[0]["cases"]) == 6
    print("Input           Reference    Cycles          Instructions    Wall")
    for name in totals[0]["cases"]:
        for old in ("stock", "dispatch"):
            ratios = []
            for run in totals:
                case = run["cases"][name]
                for rec in case.values():
                    assert rec["iterations"] > 0 and len(rec["samples"]) == 2 * run["rounds"]

                def value(key, metric):
                    return median(s[metric] for s in case[key]["samples"])

                ratios.append([value(old, k) / value("single", k)
                               for k in ("cycles", "instructions", "us")])
            print(f"{name:16} {old:10}", "   ".join(f"{a:5.2f} / {b:5.2f}" for a, b in zip(*ratios)))
    runs = []
    for suffix in ("", "-confirm"):
        data = load(suffix)
        assert data["sasso"] == totals[len(runs)]["pin"]
        assert data["cpu"] == totals[len(runs)]["cpu"]
        rows = {}
        for r in data["measurements"]:
            key = r["case"], r["variant"]
            assert key not in rows and key[0] in cases and key[1] in MODES
            assert len(r["stock_us"]) == len(r["candidate_us"]) == 2 * data["rounds"]
            speedup = median(r["stock_us"]) / median(r["candidate_us"])
            assert isclose(speedup, r["speedup"])
            old, new = r["instructions"]
            assert min(old, new) > 0
            rows[key] = speedup, 100 * (new / old - 1)
        runs.append(rows)
    first, second = runs
    assert list(first) == list(reversed(second))
    assert set(first) == {(name, mode) for name in cases if name not in
                          ("dispatch_changing", "dimension_guards") for mode in MODES}
    print("Input           Variant        Wall speedup      Instruction change")
    for name, variant in first:
        a, x = first[name, variant]
        b, y = second[name, variant]
        print(f"{name:16} {variant:12} {a:5.2f} / {b:5.2f}    {x:+6.2f}% / {y:+6.2f}%")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=Path("results/dimensions"))
    report(parser.parse_args().folder)
