"""Validate published loop measurements and report paired medians."""
from argparse import ArgumentParser
import json
from pathlib import Path
from statistics import median

from segments_report import ROOT, delta

MODES = ("append", "prefix", "split", "stable")
CASES = ("bootstrap", "utility_api", "utility_long", "utility_flip", "bulma",
         "fontawesome", "large", "bootstrap-c", "utility_api-c")


def counts(data):
    assert data["inputs"] == 176
    assert set(data["cases"]) == {*CASES[:7], "utility_updates", "utility_override",
                                  "licm_guards", "licm_shadow"}
    for name, styles in data["cases"].items():
        assert set(styles) == {"expanded", "compressed"}
        for style, row in styles.items():
            prev, candidate = (row["hist"][k] for k in ("off", "stable"))
            assert all(k.startswith("expr.") for k in prev)
            if name in ("bootstrap", "utility_api"):
                assert candidate["loop.capture/6"] == 232 and candidate["loop.replay/6"] == 1090
                assert candidate["second.capture/3"] == 230 and candidate["second.taken/0"] == 2
                assert candidate["update.skip/0"] == candidate["second.replay/3"] == 1080
                assert prev["expr.map-get/0"] - candidate["expr.map-get/0"] == 6493
            if name in ("bulma", "fontawesome", "large", "licm_shadow"):
                assert prev == candidate
            if name == "utility_updates":
                assert candidate["update.skip/0"] == candidate["second.taken/0"] == 1
            if name == "utility_override":
                assert "update.skip/0" not in candidate and candidate["second.replay/1"] == 2
            if name == "utility_long":
                assert candidate["second.replay/3"] == 1023
            if name == "utility_flip":
                assert candidate["second.invalid/0"] == 1 and candidate["second.replay/3"] == 511
            assert tuple(row["meters"]) == MODES
            if style == "expanded":
                print(name, "eval_expr_inner", prev["expr.all/0"], candidate["expr.all/0"])
                for field in ("alloc", "bytes", "realloc", "copy_bytes"):
                    values = [v["total"][field] for v in row["meters"].values()]
                    print(f"  {field}", *values, f"({delta(values[0], values[-1]):+.2f}%)")


def timing(runs, names, modes, pairs):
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
    print("Wall and cycle ratios (wins), instruction change on CPUs", *(r["cpu"] for r in runs))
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
                values.append(f"{median(changes):+.3f}%")
                results.append(" ".join(values))
            print(f"{name:14} {candidate:7} vs {reference:6}", " | ".join(results))


def report(folder):
    def load(key):
        return json.loads((folder / f"utility-{key}.json").read_text())

    maps = load("maps")
    old = json.loads((ROOT / "results/segments/segments-maps.json").read_text())
    assert maps["version"] == "1.104.1" and maps["combinations"] == 72 and maps["rows"] == 48
    assert maps["errors"] == old["errors"]
    for case in ("utility/error.scss", "licm/error.scss"):
        assert set(maps[case]["observed"]) == {"mapped", "splice-append", "utility-prefix", "utility-split", "utility-stable"}
        assert all(v == maps[case]["dart"] for v in maps[case]["observed"].values())
    assert set(maps["sha256"]) == {*old["sha256"], "updates.scss", "override.scss", "rows.scss"}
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
    timing([load("time"), load("time-confirm")], CASES, MODES, [(m, "append") for m in MODES[1:]])
    timing([load("stock"), load("stock-confirm")], ("bootstrap", "bulma", "utility_api"),
           ("stock", "append", "stable"), [("stable", "append"), ("stable", "stock")])
    timing([load("control"), load("control-confirm")], ("large", "fontawesome", "bulma"),
           ("append", "stable", "repeat"), [("stable", "append"), ("stable", "repeat"), ("repeat", "append")])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/utility")
    report(parser.parse_args().folder)
