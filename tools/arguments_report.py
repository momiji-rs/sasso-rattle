"""Validate saved call counts and compare compiler builds within each timing pass."""
from argparse import ArgumentParser
import json
from pathlib import Path
from statistics import median

from segments_report import ROOT, delta

MODES = ("thin", "pos", "args", "wide")
CASES = ("bootstrap", "bulma", "arg_calls", "large", "fontawesome", "bootstrap-c", "bulma-c")
SCRATCH = ("bootstrap", "bulma", "arg_global", "large", "fontawesome")


def counts(report):
    assert report["inputs"] == 165
    assert set(report["cases"]) == {*CASES[:5], *SCRATCH, "arg_late", "arg_guards"}
    for name, styles in report["cases"].items():
        assert set(styles) == {"expanded", "compressed"}
        assert styles["expanded"]["hist"] == styles["compressed"]["hist"]
        for style, data in styles.items():
            hist = data["hist"]

            def total(prefix, weighted=False):
                return sum(n * (int(k.split("/")[1]) if weighted else 1)
                           for k, n in hist.items() if k.startswith(prefix))

            assert tuple(data["meters"]) == ("thin", "pos", "scratch")
            for m in data["meters"].values():
                assert m["calls"] == total("calls.")
                assert all(0 <= v <= m["total"][k] for k, v in m["arguments"].items())
            base, pos, scratch = data["meters"].values()
            assert base == pos
            assert all(n > 0 for n in hist.values())
            for group in ("user", "other", "general"):
                assert total("calls." + group + "/", True) == total(group + ".")
            assert total("growth.other/") == total("calls.other/") - hist.get("calls.other/0", 0)
            assert total("growth.user/") <= total("calls.user/")
            if style == "expanded":
                plain = base["calls"] - total("calls.general/")
                print(name, "plain", plain, "/", base["calls"], "user/other growth",
                      total("growth.user/"), total("growth.other/"), "alloc/bytes",
                      base["arguments"]["alloc"], base["arguments"]["bytes"])
                print("  user/other/general/module arguments",
                      *(total(g + ".") for g in ("user", "other", "general", "module")))
                print("  leaves", total("expr.leaf/"), "/", total("expr."))
                for part in ("arguments", "total"):
                    for field in ("alloc", "bytes"):
                        a, b = base[part][field], scratch[part][field]
                        print(f"  {part} {field} {a} -> {b} ({delta(a, b):+.2f}%)")


def timing(runs, cases, modes):
    assert len({run["cpu"] for run in runs}) == 2
    assert len({(run["pin"], run["rustc"], run["rounds"]) for run in runs}) == 1
    for run, order in zip(runs, (cases, cases[::-1]), strict=True):
        assert tuple(run["cases"]) == order
        for name, row in run["cases"].items():
            assert row["iterations"] == runs[0]["cases"][name]["iterations"] > 1
            assert tuple(row["samples"]) == modes
            for samples in row["samples"].values():
                assert len(samples) == run["rounds"] * 2 > 0
                assert all(set(s) == {"us", "cycles", "instructions"} and min(s.values()) > 0 for s in samples)
    print("CPUs", *(run["cpu"] for run in runs))
    print("Wall ratio, cycle ratio, instruction delta, wins per CPU")
    comparisons = [(k, "thin") for k in modes[1:]]
    if "scratch" in modes:
        comparisons.append(("scratch", "pos"))
    for name in cases:
        for mode, reference in comparisons:
            results = []
            for run in runs:
                samples = run["cases"][name]["samples"]
                pairs = list(zip(samples[reference], samples[mode], strict=True))
                values = []
                for key in ("us", "cycles"):
                    ratios = [a[key] / b[key] for a, b in pairs]
                    values.append(f"{median(ratios):.3f}x ({sum(x > 1 for x in ratios)}/{len(pairs)})")
                changes = [delta(a["instructions"], b["instructions"]) for a, b in pairs]
                values.append(f"{median(changes):+.3f}% ({sum(x < 0 for x in changes)}/{len(pairs)})")
                results.append(" ".join(values))
            print(f"{name:14} {mode:7} vs {reference:4}", " | ".join(results))


def report(folder):
    def load(key):
        return json.loads((folder / f"arguments-{key}.json").read_text())

    maps = load("maps")
    previous = json.loads((ROOT / "results/segments/segments-maps.json").read_text())
    assert maps["version"] == "1.104.1" and maps["combinations"] == 72
    assert maps["errors"] == previous["errors"]
    hashes = maps["sha256"]
    assert set(hashes) == {*previous["sha256"], "calls.scss", "arg-guards.scss", "late.scss", "global.scss"}
    for name, row in hashes.items():
        if name in previous["sha256"]:
            assert row == previous["sha256"][name]
        assert set(row) == {"expanded", "compressed"}
        for values in row.values():
            assert set(values) == {"css", "mappings"} and all(len(bytes.fromhex(s)) == 32 for s in values.values())
    assert maps["undefined_argument"][0] == maps["undefined_argument"][1]
    assert len(maps["single_rest"]) == 2 and all(p["stock"] != p["dart"] for p in maps["single_rest"])
    for key in ("spec", "timed-spec"):
        spec = load(key)
        assert spec["cases"] == 13841 and spec["engines"] == ["base", *MODES[1:], "scratch"]
        assert set(spec["base"]) == {"expanded", "compressed"}
        assert all(sum(v.values()) == spec["cases"] for v in spec["base"].values())
        assert not spec["differences"]
        print(key, len(spec["differences"]), "stack location differences")
    counts(load("counts"))
    timing([load("time"), load("time-confirm")], CASES, MODES)
    timing([load("scratch"), load("scratch-confirm")], SCRATCH, ("thin", "pos", "scratch"))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/arguments")
    report(parser.parse_args().folder)
