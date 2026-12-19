"""Check the instruction, wall-time and eligibility data from experiment 30."""
from argparse import ArgumentParser
import json
from math import isclose
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
MODES = ("off", "one", "bounded")
FOLDS = {
    # distinct inputs, stored, hits, capacity bypasses
    "memo_same": (1, 1, 1023, 0),
    "memo_rotate": (21, 21, 1003, 0),
    "memo_limit": (33, 32, 961, 31),
    "memo_unique": (1024, 32, 0, 992),
}


def report(folder):
    def load(suffix):
        return json.loads((folder / f"pathmemo{suffix}.json").read_text())

    spec = load("-spec")
    assert load("-timed-spec") == spec
    assert spec["engines"] == ["base", *MODES] and not spec["differences"]
    assert all(sum(v.values()) == spec["cases"] for v in spec["base"].values())
    d = load("-counts")
    assert d["errors"]["version"] == "1.104.1"
    expanded, compressed = d["errors"]["dart"]
    assert expanded == compressed and min(expanded[1:]) > 0
    previous = json.loads((ROOT / "results/plans/plans-counts.json").read_text())
    print(spec["cases"], "cases per style and build, zero differences")
    print(d["inputs"], "CSS inputs and one late error per style")
    for style in ("expanded", "compressed"):
        rows = {k: v[style] for k, v in d["cases"].items()}
        for name, modes in rows.items():
            assert list(modes) == list(MODES) and not modes["off"]
            for mode in MODES[1:]:
                counts = modes[mode]
                for label, n in counts.items():
                    event, key = label.split(".", 1)
                    if event == "miss":
                        assert n == sum(counts.get(f"{e}.{key}", 0) for e in ("stored", "rejected", "other"))

        def total(name, mode, event):
            return sum(n for k, n in rows[name][mode].items() if k.startswith(event + "."))

        before = previous["cases"]["bulma"][style]["all"]
        target = "bulmaStringToNumber/1"
        digits = [k for k in before if k.startswith("quoted-") and k.endswith("." + target)]
        calls = before["function." + target]
        assert len(digits) == 21 and calls == 1674
        for mode, hits in (("one", 27), ("bounded", calls - len(digits))):
            assert rows["bulma"][mode] == {"hit." + target: hits, "stored." + target: calls - hits,
                                           "miss." + target: calls - hits}
            assert total("bootstrap", mode, "rejected") == total("bootstrap", mode, "miss") == 114
            assert not total("bootstrap", mode, "hit")
            assert not rows["fontawesome"][mode] and not rows["large"][mode]
            assert rows["memo_changing"][mode]["rejected.inspect-state/1"] == 1024
            assert rows["memo_shadow"][mode]["rejected.size/1"] == 3
            guard = rows["memo_guards"][mode]
            assert guard["rejected.probe/1"] == 10 and guard["stored.swap/1"] == 2
            assert guard["rejected.condition/1"] == guard["rejected.lazy/1"] == 2
            assert guard["hit.swap/1"] == 1
        assert rows["memo_guards"]["bounded"]["stored.probe/1"] == 2
        for name, (distinct, stored, hits, full) in FOLDS.items():
            row = rows[name]["bounded"]
            assert row["stored.score/1"] == stored
            assert row.get("hit.score/1", 0) == hits and row.get("full.score/1", 0) == full
            assert rows[name]["one"].get("hit.score/1", 0) == (1023 if distinct == 1 else 0)
        print(style, "Bulma hits", total("bulma", "one", "hit"), "/", total("bulma", "bounded", "hit"))
    runs = []
    builds = set()
    for suffix in ("", "-confirm"):
        data = load(suffix)
        builds.add((data["sasso"], data["rustc"], data["model"]))
        results = {}
        for r in data["measurements"]:
            key = r["case"], r["variant"]
            assert key not in results and key[0] in d["cases"]
            assert len(r["stock_us"]) == len(r["candidate_us"]) == 2 * data["rounds"] > 0
            ratio = median(r["stock_us"]) / median(r["candidate_us"])
            assert isclose(ratio, r["speedup"])
            old, new = r["instructions"]
            assert min(old, new) > 0
            results[key] = ratio, 100 * (new / old - 1)
        runs.append(results)
    first, second = runs
    real = ("bootstrap", "bulma")
    expected = {(n, "bounded") for n in (*real, *FOLDS, "large", "fontawesome", "memo_changing")}
    expected.update((n, "one") for n in (*real, *FOLDS))
    expected.update((n, v) for n in real for v in ("overhead", "enabled"))
    assert set(first) == expected and list(first) == list(reversed(second)) and len(builds) == 1
    print("Input           Variant     Wall ratio          User instructions")
    for name, mode in first:
        a, x = first[name, mode]
        b, y = second[name, mode]
        print(f"{name:15} {mode:10} {a:6.3f} / {b:6.3f}    {x:+7.3f}% / {y:+7.3f}%")

    print("Matched compiles, reference / bounded (wall, cycles, instructions)")
    orders = []
    for suffix in ("-stock", "-stock-confirm"):
        series = load(suffix)
        assert (series["pin"], series["rustc"]) == (data["sasso"], data["rustc"])
        assert set(series["cases"]) == {*real, "fontawesome", "large"}
        orders.append(list(series["cases"]))
        for name, case in series["cases"].items():
            samples = case["samples"]
            assert set(samples) == {"stock", "plans", "bounded"} and case["iterations"] >= 2
            assert all(len(v) == 2 * series["rounds"] > 0 for v in samples.values())
            for ref in ("stock", "plans"):
                ratios = []
                for metric in ("us", "cycles", "instructions"):
                    values = {k: median(r[metric] for r in records) for k, records in samples.items()}
                    assert min(values.values()) > 0
                    ratios.append(values[ref] / values["bounded"])
                print(f"{series['cpu']:2} {name:14} {ref:6}", *(f"{x:.3f}" for x in ratios))
    assert orders[0] == list(reversed(orders[1]))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/pathmemo")
    report(parser.parse_args().folder)
