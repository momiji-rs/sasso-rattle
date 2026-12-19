"""Validate experiment 44 captures, including measured fallback behavior."""
from argparse import ArgumentParser
import json
from pathlib import Path
from statistics import median

from utility_report import ROOT, delta, timing

MODES = ("stable", "class", "block", "join")
CASES = ("bootstrap", "utility_api", "leaf_flat", "leaf_join", "bulma", "fontawesome",
         "large", "extend_heavy", "bootstrap-c", "utility_api-c")


def counts(data):
    assert data["inputs"] == 180
    assert set(data["cases"]) == {*CASES[:8], "leaf_groups", "leaf_values", "matrix"}
    for name, styles in data["cases"].items():
        assert set(styles) == {"expanded", "compressed"}
        for style, row in styles.items():
            hist, meters = row["hist"], row["meters"]
            assert tuple(meters) == MODES
            assert all(v["calls"]["eval_style_rule"] == hist["rule.all/0"] for v in meters.values())
            assert all(v["phases"]["emit"] == meters["stable"]["phases"]["emit"] for v in meters.values())
            assert all(v["phases"]["extend"] == meters["stable"]["phases"]["extend"] for v in meters.values())
            groups = sum(n for k, n in hist.items() if k.startswith("leaf."))
            saved = meters["class"]["total"]["alloc"] - meters["block"]["total"]["alloc"]
            assert saved == groups + hist.get("leaf.top/0", 0)
            visits = meters["stable"]["calls"]["eval_expr_inner"] - meters["join"]["calls"]["eval_expr_inner"]
            assert visits == 5 * hist.get("rule.joined/0", 0)
            if name in ("leaf_flat", "leaf_join"):
                assert hist["rule.all/0"] == hist["rule.class/0"] == hist["leaf.top/0"] == 2048
                assert hist.get("rule.joined/0", 0) == (2048 if name == "leaf_join" else 0)
            if name == "utility_api":
                assert hist["rule.joined/0"] == hist["rule.all/0"] == 1349
                assert hist["leaf.top/0"] + hist["leaf.root/0"] == 1349
            if style == "expanded":
                print(name, hist)
                for field in ("alloc", "bytes", "realloc", "copy_bytes"):
                    values = [v["total"][field] for v in meters.values()]
                    print(f"  {field}", *values, f"({delta(values[0], values[-1]):+.2f}%)")
                for phase in ("rules", "expressions", "extend", "emit"):
                    print(" ", phase, *(v["phases"][phase]["alloc"] for v in meters.values()))


def report(folder):
    def load(key):
        return json.loads((folder / f"leaf-{key}.json").read_text())

    maps = load("maps")
    old = json.loads((ROOT / "results/segments/segments-maps.json").read_text())
    assert maps["version"] == "1.104.1" and maps["combinations"] == 72 and maps["classes"] == 48
    assert maps["errors"] == old["errors"]
    expanded, compressed = (maps["invisible"][k] for k in ("expanded", "compressed"))
    assert compressed["dart"] == compressed["stock"]
    assert expanded["dart"].count("\n\n") == 1
    assert expanded["dart"].replace("\n\n", "\n") == expanded["stock"]
    for case in ("leaf/error.scss", "utility/error.scss"):
        assert set(maps[case]["observed"]) == {"mapped", "utility-stable", "leaf-class", "leaf-block", "leaf-join"}
        assert all(v == maps[case]["dart"] for v in maps[case]["observed"].values())
    assert set(maps["sha256"]) == {*old["sha256"], "flat.scss", "join.scss", "groups.scss",
                                  "values.scss", "classes.scss"}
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
    assert tuple(memory["peak_kib"]) == CASES[:8]
    for name, row in memory["peak_kib"].items():
        assert tuple(row) == MODES
        assert all(len(s) == memory["rounds"] and min(s) > 0 for s in row.values())
        print(name, "peak MiB", *(f"{median(s)/1024:.2f}" for s in row.values()))
    timing([load("time"), load("time-confirm")], CASES, MODES, [(m, "stable") for m in MODES[1:]])
    timing([load("stock"), load("stock-confirm")], ("bootstrap", "bulma", "utility_api", "large", "leaf_join",
                                                     "fontawesome", "extend_heavy"),
           ("stock", "stable", "join"), [("join", "stable"), ("join", "stock")])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/leaf")
    report(parser.parse_args().folder)
