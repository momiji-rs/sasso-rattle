"""Validate the interpolation captures and summarize paired changes."""
from argparse import ArgumentParser
import json
from pathlib import Path
from statistics import median

from segments_report import ROOT, delta

MODES = ("pos", "single", "buffer", "append")
CASES = ("bootstrap", "bulma", "splice_raw", "splice_join", "plans_compose",
         "fontawesome", "large", "bootstrap-c", "bulma-c")
LABELS = ("single.shared", "single.formatted", "multi.bytes", "helper.buffer", "helper.append")


def counts(data):
    assert data["inputs"] == 169
    assert set(data["cases"]) == {*CASES[:7], "splice_nested", "splice_values", "plans_guard"}
    for name, styles in data["cases"].items():
        assert set(styles) == {"expanded", "compressed"}
        for style, row in styles.items():
            meters = row["meters"]
            assert tuple(meters) == MODES
            assert all(v["calls"] == meters["pos"]["calls"] for v in meters.values())
            totals = dict.fromkeys(LABELS, 0)
            sizes = dict.fromkeys(LABELS, 0)
            for key, count in row["hist"].items():
                label, length = key.split("/")
                assert count > 0 and int(length) >= 0
                totals[label] += count
                sizes[label] += count * int(length)
            if name == "splice_raw":
                assert totals["single.shared"] == 2048 and sizes["single.shared"] == 40960
            if name == "splice_join":
                assert totals["multi.bytes"] == 3072
            if name == "plans_compose":
                assert totals["helper.append"] == 2048
            if name == "splice_nested":
                assert totals["helper.append"] > 0
            if style == "expanded":
                print(name, "hits/bytes", *(f"{totals[k]}/{sizes[k]}" for k in LABELS))
                for field in ("alloc", "bytes", "realloc", "copy_bytes"):
                    values = [v["total"][field] for v in meters.values()]
                    print(f"  {field}", *values, f"({delta(values[0], values[-1]):+.2f}%)")


def timing(runs, names, modes):
    assert runs[0]["cpu"] != runs[1]["cpu"]
    assert len({(r["pin"], r["rustc"], r["rounds"]) for r in runs}) == 1
    for run, order in zip(runs, (names, names[::-1]), strict=True):
        assert tuple(run["cases"]) == order
        for name, row in run["cases"].items():
            assert row["iterations"] == runs[0]["cases"][name]["iterations"] > 1
            assert tuple(row["samples"]) == modes
            for samples in row["samples"].values():
                assert len(samples) == run["rounds"] * 2 > 0
                assert all(set(s) == {"us", "cycles", "instructions"} and min(s.values()) > 0 for s in samples)
    print("Wall ratio, cycle ratio, instruction change and wins on CPUs", *(r["cpu"] for r in runs))
    pairs = [(m, "pos") for m in modes if m not in ("pos", "stock")]
    if "stock" in modes:
        pairs.append(("append", "stock"))
    for name in names:
        for candidate, reference in pairs:
            results = []
            for run in runs:
                rec = run["cases"][name]["samples"]
                passes = list(zip(rec[reference], rec[candidate], strict=True))
                values = []
                for event in ("us", "cycles"):
                    ratios = [a[event] / b[event] for a, b in passes]
                    values.append(f"{median(ratios):.3f}x ({sum(x > 1 for x in ratios)}/{len(passes)})")
                changes = [delta(a["instructions"], b["instructions"]) for a, b in passes]
                values.append(f"{median(changes):+.3f}% ({sum(x < 0 for x in changes)}/{len(passes)})")
                results.append(" ".join(values))
            print(f"{name:14} {candidate:7} vs {reference:5}", " | ".join(results))


def report(folder):
    def load(key):
        return json.loads((folder / f"splice-{key}.json").read_text())

    maps = load("maps")
    old = json.loads((ROOT / "results/segments/segments-maps.json").read_text())
    assert maps["version"] == "1.104.1" and maps["combinations"] == 72 and maps["strings"] == 48
    assert maps["errors"] == old["errors"] and maps["error"]["dart"] == maps["error"]["observed"]
    for d, r in zip(maps["invalid"]["dart"], maps["invalid"]["observed"], strict=True):
        assert r == [d[0], 0, 0] and r != d
    assert set(maps["sha256"]) == {*old["sha256"], "raw.scss", "join.scss", "values.scss",
                                  "nested.scss", "strings.scss"}
    for name, row in maps["sha256"].items():
        if name in old["sha256"]:
            assert row == old["sha256"][name]
        assert set(row) == {"expanded", "compressed"}
        for v in row.values():
            assert set(v) == {"css", "mappings"} and all(len(bytes.fromhex(s)) == 32 for s in v.values())
    for key in ("spec", "timed-spec"):
        spec = load(key)
        assert spec["cases"] == 13841 and spec["engines"] == ["base", *MODES[1:]]
        assert set(spec["base"]) == {"expanded", "compressed"}
        assert all(sum(v.values()) == spec["cases"] for v in spec["base"].values())
        assert not spec["differences"]
    counts(load("counts"))
    memory = load("memory")
    assert tuple(memory["peak_kib"]) == CASES[:7]
    for name, row in memory["peak_kib"].items():
        assert tuple(row) == MODES
        assert all(len(s) == memory["rounds"] and min(s) > 0 for s in row.values())
        print(name, "peak MiB", *(f"{median(s)/1024:.2f}" for s in row.values()))
    timing([load("time"), load("time-confirm")], CASES, MODES)
    timing([load("stock"), load("stock-confirm")], CASES[:3], ("stock", "pos", "append"))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/splice")
    report(parser.parse_args().folder)
