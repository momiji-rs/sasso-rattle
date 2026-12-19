"""Verify the selector decisions and replay the paired full-compile results."""
from argparse import ArgumentParser
import json
from math import isclose
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
MODES = ("before_cache", "after_cache")


def report(folder):
    def load(suffix):
        return json.loads((folder / f"lists{suffix}.json").read_text())

    spec = load("-spec")
    assert load("-timed-spec") == spec
    assert spec["engines"] == ["base", *MODES] and not spec["differences"]
    assert all(sum(v.values()) == spec["cases"] for v in spec["base"].values())
    d = load("-counts")
    assert d["version"] == "1.104.1" and len(d["errors"]) == 2 and d["errors"][0] == d["errors"][1]
    prior = json.loads((ROOT / "results/hotspots/hotspots-selectors.json").read_text())
    mappings = 0
    for name, styles in d["cases"].items():
        for style in ("expanded", "compressed"):
            row = styles[style]
            if "mapping_sha256" in row:
                assert len(row["mapping_sha256"]) == 64
                mappings += 1
            old = row["baseline"]["counts"]
            assert not old["kept"] and not old["checked"]
            for mode in MODES:
                c = row[mode]["counts"]
                assert c["kept"] <= c["checked"] <= c["entries"]
                assert c == styles["expanded"][mode]["counts"]
                assert c["extended"] == old["extended"]
                assert c["parsed"] + c["cached"] + c["kept"] == old["parsed"] + old["cached"]
                assert old["parsed"] - c["parsed"] == old["independent"] - c["independent"]
                if name in ("bootstrap", "bulma"):
                    ref = prior[name][style]
                    assert ref["rule.parse"] == old["parsed"]
                    assert ref["list.identical"] == old["parsed"] - c["parsed"]
                if name in ("list_first", "list_last", "list_unsupported") or name.startswith("cached_"):
                    assert c["kept"] == 0
                if name.startswith("cached_"):
                    assert c["cached"] == old["cached"] == 511
                    assert c["checked"] == (512 if mode == "before_cache" else 1)
                if name in ("list_unique", "list_repeat", "list_long"):
                    assert c["kept"] == 512
    assert mappings == 22
    print(spec["cases"], "SCSS cases per style and build, zero differences")
    print(d["inputs"], "CSS cases,", len(d["cases"]), "map comparisons,", mappings // 2,
          "Dart Sass mapping comparisons per style")
    print("Input              Check    Parsed    Kept  Alloc saved    Bytes saved    Wall ratio     User instructions")
    seen = set()
    builds = set()
    for group in ("", "-cached"):
        runs = []
        for suffix in ("", "-confirm"):
            data = load(group + suffix)
            builds.add((data["sasso"], data["rustc"], data["model"]))
            assert data["sasso"] and data["rounds"] > 0
            rows = {}
            for r in data["measurements"]:
                key = r["case"], r["variant"]
                assert key not in rows and key[0] in d["cases"] and key[1] in MODES
                assert len(r["stock_us"]) == len(r["candidate_us"]) == 2 * data["rounds"]
                speedup = median(r["stock_us"]) / median(r["candidate_us"])
                assert isclose(speedup, r["speedup"])
                old, new = r["instructions"]
                assert min(old, new) > 0
                rows[key] = speedup, 100 * (new/old - 1)
            runs.append(rows)
        first, second = runs
        assert list(first) == list(reversed(second))
        assert not set(first).intersection(seen)
        seen.update(first)
        for name, mode in first:
            a, x = first[name, mode]
            b, y = second[name, mode]
            row = d["cases"][name]["expanded"]
            base, result = row["baseline"], row[mode]
            old, new = base["counts"], result["counts"]
            alloc = base["total"]["alloc"] - result["total"]["alloc"]
            saved = base["total"]["bytes"] - result["total"]["bytes"]
            print(f"{name:19} {mode.split('_')[0]:6} {old['parsed']:3}→{new['parsed']:3} {new['kept']:5}"
                  f" {alloc:10,} {saved:14,}     {a:4.2f} / {b:4.2f}   {x:+6.2f}% / {y:+6.2f}%")
    assert len(seen) == 28 and len(builds) == 1


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/lists")
    report(parser.parse_args().folder)
