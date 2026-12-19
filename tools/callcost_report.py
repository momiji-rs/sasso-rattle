"""Reconcile per-operation clones with phase totals and replay the paired runs."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path

from callcost_bench import BIN, CASES, LONG, MODES, ROOT
from reads_report import read, timing


def validate(folder):
    def load(key):
        return read(folder / f"callcost-{key}.json")

    prior = ROOT / "results/reads"
    maps = load("maps")
    old = read(prior / "reads-maps.json")
    assert maps["version"] == old["version"] == "1.104.1"
    assert maps["errors"] == old["errors"] and maps["combinations"] == 72
    assert set(maps["sha256"]) == {"matrix.scss", "guards.scss", "weave.scss", "parse.scss",
                                  "aliases.scss", "grow.scss"}
    for name, styles in maps["sha256"].items():
        if name in old["sha256"]:
            assert styles == old["sha256"][name]
        assert set(styles) == {"expanded", "compressed"}
        for row in styles.values():
            assert set(row) == {"css", "mappings"} and all(len(bytes.fromhex(h)) == 32 for h in row.values())

    for prefix in ("", "timed-"):
        spec = load(prefix + "spec")
        baseline = read(prior / f"reads-{prefix}spec.json")
        assert spec["pin"] == baseline["pin"] and spec["cases"] == 13841
        assert spec["engines"] == ["base", *MODES] and spec["base"] == baseline["base"]
        assert load(prefix + "overflow") == read(prior / f"reads-{prefix}overflow.json")
        assert not spec["differences"]

    data = load("counts")
    old = read(prior / "reads-phases.json")
    assert data["inputs"] == 187
    assert set(data["cases"]) == set(old) | {"aliases", "grow"}
    for name, styles in data["cases"].items():
        assert set(styles) == {"expanded", "compressed"}
        for style, records in styles.items():
            assert tuple(records) == tuple(BIN)
            if name in old:
                assert records["cold"]["phases"].get("builtins") == old[name][style].get("builtins")
            for mode, rec in records.items():
                ops = rec["operations"]
                combined = Counter()
                for row in ops.values():
                    combined.update({k: v for k, v in row.items() if k not in ("calls", "moved", "reuse")})
                assert combined == rec["phases"].get("builtins", {})
                assert all(0 <= v <= rec["total"][k] for k, v in rec["builtins"].items())
                wrapper = ops.get("wrapper:map:set", {})
                reused = wrapper.get("reuse", 0)
                moved = wrapper.get("moved", 0)
                assert wrapper.get("calls", 0) == reused + moved + ops.get("map:set", {}).get("calls", 0)
                assert reused == ({"bulma": 1047, "aliases": 2, "grow": 511}.get(name, 0)
                                  if mode == "reuse" else 0)
                if mode == "cold":
                    assert not moved
            if name in ("bulma", "grow"):
                cold, move, reuse = records.values()
                assert reuse["total"]["bytes"] < move["total"]["bytes"] <= cold["total"]["bytes"]
                assert reuse["phases"]["builtins"]["string"] < move["phases"]["builtins"]["string"]
            if name in ("bootstrap", "fontawesome", "large"):
                assert records["cold"] == records["move"] == records["reuse"]
    reasons = load("owners")
    extra = load("detach")
    assert extra["inputs"] == 188
    assert set(reasons) == {"bulma", "aliases", "grow"}
    assert set(extra["cases"]) == {*reasons, "lookups"}
    for name, styles in extra["cases"].items():
        assert set(styles) == {"expanded", "compressed"}
        for style, pair in styles.items():
            before, after = pair["reuse"], pair["detach"]
            if name in reasons:
                ref = data["cases"][name][style]["reuse"]
                assert before["builtins"] == ref["phases"]["builtins"]
                assert before["wrapper"] == ref["operations"]["wrapper:map:set"]
                counts = reasons[name][style]
                assert sum(counts.values()) == before["wrapper"].get("moved", 0)
            if name == "bulma":
                assert reasons[name][style]["weak_handle"] == 420
                assert after["wrapper"] == {"calls": 1509, "reuse": 1467}
                assert after["builtins"]["string"] == 6921
            elif name == "lookups":
                assert before["wrapper"]["moved"] == after["wrapper"]["reuse"] == 5
                assert after["builtins"] == {}
            else:
                assert before == after
    return data["cases"]


def report(folder):
    cases = validate(folder)
    rows, passes = timing(folder, "time", CASES, "callcost", "cold", MODES, LONG)
    long, n = timing(folder, "long", LONG, "callcost", "cold", MODES, LONG)
    assert passes == n and list(rows["bootstrap"]) == list(long["bootstrap"])
    template = (ROOT / "callcost/results.html").read_text()
    payload = json.dumps(dict(cases=cases, rows=rows, long=long, passes=passes), allow_nan=False)
    return template.replace("__RESULTS__", payload.replace("<", r"\u003c"))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/callcost")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    html = report(args.folder)
    path = args.folder / "callcost.html"
    if args.write:
        path.write_text(html)
    elif html != path.read_text():
        raise SystemExit(f"{path} differs from the captures")
