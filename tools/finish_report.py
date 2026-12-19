"""Validate the captured selector results and report matched-pass changes."""
from argparse import ArgumentParser
import json
from pathlib import Path
from statistics import median

from segments_report import ROOT, delta

MODES = ("thin", "reuse", "direct")
TIMED = ("bootstrap", "bulma", "extend_heavy", "weave", "parse", "bootstrap-c", "bulma-c", "parse-c")


def counts(data):
    assert data["inputs"] == 161
    assert set(data["cases"]) == {*TIMED[:5], "large", "fontawesome", "segment_guards", "finish_mixed"}
    previous = json.loads((ROOT / "results/segments/segments-counts.json").read_text())["cases"]
    for name, styles in data["cases"].items():
        assert set(styles) == {"expanded", "compressed"}
        assert styles["expanded"]["hist"] == styles["compressed"]["hist"]
        for style, row in styles.items():
            meters = row["meters"]
            assert tuple(meters) == MODES
            base, reuse, direct = meters.values()
            assert base["calls"] == reuse["calls"] == direct["calls"]
            if name in previous:
                old = previous[name][style]["thin"]
                assert all(base[key] == old[key] for key in base)
            if name == "parse":
                assert base == reuse and not row["hist"]
            if name in ("bootstrap", "bulma", "extend_heavy", "weave"):
                assert reuse == direct and direct["extend"]["alloc"] < base["extend"]["alloc"]
            if name == "large":
                assert base == reuse == direct
            if style == "expanded":
                hist = row["hist"]
                totals = [sum(n for key, n in hist.items() if key.startswith("finish." + event + "/"))
                          for event in ("reuse", "drop", "rewrite")]
                assert sum(totals) == sum(hist.values())
                if name == "finish_mixed":
                    assert min(totals) > 0
                print(name, "reuse/drop/rewrite", *totals)
                for part in ("total", "extend"):
                    for field in ("alloc", "bytes"):
                        a, b = base[part][field], direct[part][field]
                        print(f"  {part} {field} {a} -> {b} ({delta(a, b):+.2f}%)")


def timing(runs):
    assert runs[0]["cpu"] != runs[1]["cpu"]
    assert len({(r["pin"], r["rustc"], r["rounds"]) for r in runs}) == 1
    print("CPUs", *(r["cpu"] for r in runs))
    for i, run in enumerate(runs):
        assert tuple(run["cases"]) == TIMED[::1-2*i]
        for name, row in run["cases"].items():
            assert row["iterations"] == runs[0]["cases"][name]["iterations"] > 1
            assert tuple(row["samples"]) == (MODES + ("owned",) if name.startswith("parse") else MODES)
            for samples in row["samples"].values():
                assert len(samples) == run["rounds"] * 2 > 0
                assert all(set(s) == {"us", "cycles", "instructions"} and min(s.values()) > 0 for s in samples)

    print("candidate vs reference, wall ratio (wins), cycle ratio (wins), instruction change")
    for name in TIMED:
        comparisons = [("reuse", "thin"), ("direct", "thin")]
        if name.startswith("parse"):
            comparisons.append(("direct", "owned"))
        for candidate, reference in comparisons:
            results = []
            for run in runs:
                samples = run["cases"][name]["samples"]
                pairs = list(zip(samples[reference], samples[candidate], strict=True))
                values = []
                for key in ("us", "cycles"):
                    ratios = [a[key] / b[key] for a, b in pairs]
                    values.append(f"{median(ratios):.3f}x ({sum(x > 1 for x in ratios)}/{len(pairs)})")
                changes = [delta(a["instructions"], b["instructions"]) for a, b in pairs]
                values.append(f"{median(changes):+.3f}% ({sum(x < 0 for x in changes)}/{len(pairs)})")
                results.append(" ".join(values))
            print(f"{name:14} {candidate} vs {reference}", " | ".join(results))


def report(folder):
    def load(key):
        return json.loads((folder / f"finish-{key}.json").read_text())

    spec = load("spec")
    assert spec == load("timed-spec") and not spec["differences"]
    assert spec["engines"] == ["base", "reuse", "direct"]
    assert set(spec["base"]) == {"expanded", "compressed"}
    assert all(sum(row.values()) == spec["cases"] == 13841 for row in spec["base"].values())
    maps = load("maps")
    previous = json.loads((ROOT / "results/segments/segments-maps.json").read_text())
    assert all(maps[k] == previous[k] for k in ("version", "errors", "combinations"))
    assert maps["version"] == "1.104.1"
    mixed = maps["sha256"].pop("mixed.scss")
    assert maps["sha256"] == previous["sha256"]
    assert set(mixed) == {"expanded", "compressed"}
    for hashes in mixed.values():
        assert set(hashes) == {"css", "mappings"} and all(len(bytes.fromhex(h)) == 32 for h in hashes.values())
    errors = maps["empty_selector"]
    assert len(errors["dart"]) == 2
    for d, a in zip(errors["dart"], errors["observed"], strict=True):
        assert d != a and a == [d[0].splitlines()[0], *d[1:]]
    counts(load("counts"))
    timing([load("time"), load("time-confirm")])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/finish")
    report(parser.parse_args().folder)
