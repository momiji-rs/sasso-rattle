"""Validate experiment 45 captures, including measured fallback behavior."""
from argparse import ArgumentParser
import json
from pathlib import Path
from statistics import median

from utility_report import ROOT, delta, timing

MODES = ("join", "miss", "bare", "stream")
CASES = ("bootstrap", "bulma", "extend_heavy", "weave", "prune_product", "matrix",
         "large", "fontawesome", "bootstrap-c", "bulma-c")


def volume(hist, key):
    return sum(int(label.split("/")[1]) * n for label, n in hist.items() if label.startswith(key + "/"))


def counts(data):
    assert data["inputs"] == 183
    assert set(data["cases"]) == {*CASES[:8], "chains", "repeated", "extend_guards",
                                  "prune_flags", "prune_conflicts"}
    for name, styles in data["cases"].items():
        assert set(styles) == {"expanded", "compressed"}
        for style, row in styles.items():
            h, old, meters = row["hist"], row["previous"], row["meters"]
            assert tuple(meters) == MODES
            assert all(v["calls"] == meters["join"]["calls"] for v in meters.values())
            assert all(v["phases"]["emit"] == meters["join"]["phases"]["emit"] for v in meters.values())
            assert h.get("complex.attempt/0") == old.get("complex.attempt/0")
            assert h.get("bare.candidate/0", 0) == sum(h.get("bare." + key + "/0", 0)
                                                      for key in ("kept", "duplicate", "useless"))
            trimmed = volume(old, "trim.input") - volume(old, "trim.bypass") - volume(old, "trim.output")
            assert trimmed >= 0
            if name == "prune_product":
                assert h["paths.product/27"] == 24 and h["weave.kept/0"] == 648
            if name == "prune_conflicts":
                assert h["unify.empty/0"] == 2
            if name == "prune_flags":
                assert h["bare.duplicate/0"] == 3
            if name in ("bootstrap", "bulma", "extend_heavy", "weave"):
                assert trimmed == 0 and old["weave.candidate/0"] == old["weave.kept/0"]
            if style == "expanded":
                print(name, "trim", volume(old, "trim.input"), trimmed, "woven before",
                      old.get("weave.candidate/0", 0), h)
                for field in ("alloc", "bytes"):
                    for phase in ("total", "extend"):
                        values = [(v["total"] if phase == "total" else v["phases"][phase])[field]
                                  for v in meters.values()]
                        print(f"  {phase} {field}", *values, f"({delta(values[0], values[-1]):+.2f}%)")


def report(folder):
    def load(key):
        return json.loads((folder / f"prune-{key}.json").read_text())

    maps = load("maps")
    old = json.loads((ROOT / "results/segments/segments-maps.json").read_text())
    assert maps["version"] == "1.104.1" and maps["combinations"] == 72 and maps["axes"] == 24
    assert maps["errors"] == old["errors"]
    for style in ("expanded", "compressed"):
        rec = maps["repeated"][style]
        assert rec["dart"] and rec["stock"] and rec["dart"] != rec["stock"]
    for case in ("prune/error.scss", "leaf/error.scss"):
        assert set(maps[case]["observed"]) == {"mapped", "leaf-join", "prune-miss", "prune-bare", "prune-stream"}
        assert all(v == maps[case]["dart"] for v in maps[case]["observed"].values())
    assert set(maps["sha256"]) == {*old["sha256"], "flags.scss", "conflicts.scss", "product.scss", "axes.scss"}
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
        overflow = load(key.replace("spec", "overflow"))
        assert overflow["version"] == maps["version"]
        for d in spec["differences"]:
            assert d["kind"] == "overflow" and d["case"] in overflow["results"] and d["old"] != d["new"]
        print(key, len(spec["differences"]), "stack limit position differences")
    counts(load("counts"))
    memory = load("memory")
    assert tuple(memory["peak_kib"]) == CASES[:8]
    for name, row in memory["peak_kib"].items():
        assert tuple(row) == MODES
        assert all(len(s) == memory["rounds"] and min(s) > 0 for s in row.values())
        print(name, "peak MiB", *(f"{median(s)/1024:.2f}" for s in row.values()))
    timing([load("time"), load("time-confirm")], CASES, MODES, [(m, "join") for m in MODES[1:]])
    timing([load("stock"), load("stock-confirm")], CASES[:8],
           ("stock", "join", "stream"), [("stream", "join"), ("stream", "stock")])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/prune")
    report(parser.parse_args().folder)
