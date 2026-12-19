"""Check experiment 25 captures and recompute speedups and instruction deltas."""
from argparse import ArgumentParser
import json
from math import isclose
from pathlib import Path
from statistics import median


def report(folder):
    def load(suffix):
        return json.loads((folder / f"dispatch{suffix}.json").read_text())

    spec, timed, oracle = load("-spec"), load("-timed-spec"), load("-overflow")
    assert oracle["version"] == "1.104.1"
    assert not timed["differences"]
    for key in ("pin", "cases", "engines", "base"):
        assert spec[key] == timed[key]
    for counts in spec["base"].values():
        assert sum(counts.values()) == spec["cases"]
    for row in spec["differences"]:
        assert row["kind"] == "overflow" and row["case"] in oracle["results"]
    print(spec["cases"], "SCSS cases per style,", len(spec["differences"]),
          "overflow differences in default build, zero differences with timing flags")
    cases = load("-counts")
    for name, row in cases.items():
        a, b = row["fusion"], row["dispatch"]
        assert a["hits"] == b["hits"] and a["inputs"] == b["inputs"]
        assert a["memory"] == b["memory"], name
        memory, sites = b["memory"], b["binary"]
        assert memory["parse_calls"] == b["inputs"][0]
        assert sum(sites.values()) == sum(a["binary"].values())
        misses = sum(b["fallback"].values())
        assert misses + b["hits"].get("numeric.unitless/2", 0) == sites.get("numeric", 0)
        if name in ("bootstrap", "bulma", "fontawesome", "cold", "outer_write"):
            print(name, b["inputs"][:2], memory["parse_bytes"], "parser bytes,",
                  sum(sites.values()), "binary visits,", sites.get("ordinary", 0), "ordinary,",
                  misses, "numeric misses", b["fallback"])
    print("Same allocation counts, requested bytes and layouts on", len(cases), "inputs")
    fallback = cases["bootstrap"]["dispatch"]["fallback"]
    same = sum(fallback.get(f"{unit}{op}{unit}", 0) for op in (">=", "-") for unit in ("rem", "px"))
    print("Bootstrap rem/px same-unit comparisons and subtractions", same,
          f"({100 * same / sum(fallback.values()):.2f}% of numeric misses)")
    runs = []
    for suffix in ("", "-confirm"):
        data = load(suffix)
        rows = {}
        for r in data["measurements"]:
            key = r["case"], r["variant"]
            assert key not in rows and key[0] in cases
            assert len(r["stock_us"]) == len(r["candidate_us"]) == 2 * data["rounds"]
            before, after = median(r["stock_us"]), median(r["candidate_us"])
            speedup = before / after
            assert isclose(speedup, r["speedup"])
            old, new = r["instructions"]
            assert min(old, new) > 0
            rows[key] = speedup, 100 * (new / old - 1)
        runs.append(rows)
    first, second = runs
    assert list(first) == list(reversed(second))
    assert len(first) == 33
    print("Input           Variant        Wall speedup      Instruction change")
    for name, variant in first:
        a, x = first[name, variant]
        b, y = second[name, variant]
        print(f"{name:16} {variant:12} {a:5.2f} / {b:5.2f}    {x:+6.2f}% / {y:+6.2f}%")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=Path("results/dispatch"))
    report(parser.parse_args().folder)
