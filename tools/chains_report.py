"""Reconcile per-operation clones with phase totals and replay the paired runs."""
from argparse import ArgumentParser
from itertools import product
import json
from pathlib import Path
from statistics import median

from chains_bench import BIN, CASES, LONG, MODES, ROOT
from reads_report import read, timing
from chains_stress import source, digest


def validate(folder):
    def load(key):
        return read(folder / f"chains-{key}.json")

    prior = ROOT / "results/callcost"
    maps = load("maps")
    old = read(prior / "callcost-maps.json")
    assert maps["version"] == old["version"] == "1.104.1"
    assert maps["errors"] == old["errors"] and maps["combinations"] == 72
    assert set(maps["sha256"]) == {"matrix.scss", "guards.scss", "weave.scss", "parse.scss",
                                  "arity.scss", "members.scss", "outer.scss", "combined.scss"}
    for name, styles in maps["sha256"].items():
        if name in old["sha256"]:
            assert styles == old["sha256"][name]
        assert set(styles) == {"expanded", "compressed"}
        for row in styles.values():
            assert set(row) == {"css", "mappings"} and all(len(bytes.fromhex(h)) == 32 for h in row.values())

    for prefix in ("", "timed-"):
        spec = load(prefix + "spec")
        baseline = read(prior / f"callcost-{prefix}spec.json")
        assert spec["pin"] == baseline["pin"] and spec["cases"] == 13841
        assert spec["engines"] == ["base", *MODES] and spec["base"] == baseline["base"]
        assert load(prefix + "overflow") == read(prior / f"callcost-{prefix}overflow.json")
        assert not spec["differences"]

    stress = load("stress")
    assert len(stress) == 42
    for w, d, collision in product((1, 8, 31, 32, 33, 64, 65), (0, 2, 7), (False, True)):
        row = stress[f"w{w}-d{d}-c{int(collision)}"]
        assert row["source"] == digest(source(w, d, collision).encode())
        assert set(row) == {"source", "expanded", "compressed"}
        assert all(len(bytes.fromhex(value)) == 32 for value in row.values())

    counts = load("counts")
    assert counts["inputs"] == 198
    assert set(counts["cases"]) == {k.removesuffix("-c") for k in CASES}
    prev = read(ROOT / "results/passargs/passargs-counts.json")["cases"]
    maps = read(ROOT / "results/writeidx/writeidx-counts.json")["cases"]
    for name, styles in counts["cases"].items():
        assert set(styles) == {"expanded", "compressed"}
        for style, records in styles.items():
            assert tuple(records) == tuple(BIN)
            cold, index, views, joined, resume = records.values()
            for rec in records.values():
                for field, n in rec["total"].items():
                    assert n == sum(t[field] for t in rec["traffic"].values())
            for field, n in joined["total"].items():
                assert n == index["total"][field] + views["total"][field] - cold["total"][field]
            if name in prev:
                for k in ("cold", "views"):
                    assert records[k]["total"] == prev[name][style][k]["total"]
            if name in maps:
                assert index["total"] == maps[name][style]["index"]["total"]
            assert all(resume[k] == v for k, v in joined.items() if k != "counters")
            before, after = joined["counters"], resume["counters"]
            for key in ("entry", "depth", "modules", "pool"):
                assert before.get(key) == after.get(key)
            direct = joined["entries"]["enter_callable"]
            assert direct == joined["entries"]["leave_callable"]
            assert sum(sum(t.values()) for t in before.get("entry", {}).values()) == direct
            assert sum(before.get("depth", {}).get("captured", {}).values()) == direct
            assert sum(before.get("modules", {}).get("same", {}).values()) == direct
            assert after["transition"].get("restore", {}).get("0", 0) == direct
            assert before["transition"]["invalidate"]["0"] == after["transition"]["invalidate"]["0"] + direct
            def reads(rec):
                return sum(sum(rec["directory"].get(k, {}).values()) for k in ("direct", "walk", "table"))
            assert reads(before) == reads(after)
            if name in ("bulma", "bootstrap"):
                a = maps[name][style]["index"]["phases"]
                b = prev[name][style]["views"]["phases"]
                assert joined["phases"] == b | {"builtins": a["builtins"]}
    return counts["cases"]


def report(folder):
    cases = validate(folder)
    runs = {}
    for kind, sizes in (("time", CASES), ("long", LONG)):
        _, n = timing(folder, kind, sizes, "chains", "cold", tuple(BIN)[1:], LONG)
        assert n == 8
        runs[kind] = {}
        for suffix in ("", "-confirm"):
            data = read(folder / f"chains-{kind}{suffix}.json")
            runs[kind][data["cpu"]] = data["cases"]
            for key, row in data["cases"].items():
                samples = row["samples"]
                for base, after in (("joined", "resume"), ("index", "joined"), ("views", "joined")):
                    ratios = [median(a[event] / b[event] for a, b in zip(samples[base], samples[after], strict=True))
                              for event in ("instructions", "cycles", "us")]
                    print(kind, data["cpu"], key, base, after, *(round(v, 4) for v in ratios))
    assert set(runs["time"]) == set(runs["long"])
    profiles = {}
    for cpu in runs["time"]:
        data = read(folder / f"chains-profile-{cpu}.json")
        assert data["cpu"] == cpu and data["period"] == 180001 and data["event"] == "cycles:u"
        assert set(data["cases"]) == {"bootstrap", "bulma", "outer_calls"}
        for case in data["cases"].values():
            assert sum(case["exclusive"].values()) == case["rooted"] >= 1500
            assert case["rooted"] >= .9 * case["samples"]
            assert sum(case["sections"].values()) == case["exclusive"]["bindings"]
            assert set(case["sections"]) == {"enter_callable", "leave_callable", "bind_evaled_into_scope"}
        profiles[cpu] = data["cases"]
    template = (ROOT / "chains/results.html").read_text()
    payload = json.dumps(dict(cases=cases, runs=runs, profiles=profiles), allow_nan=False)
    return template.replace("__RESULTS__", payload.replace("<", r"\u003c"))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/chains")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    html = report(args.folder)
    path = args.folder / "chains.html"
    if args.write:
        path.write_text(html)
    elif html != path.read_text():
        raise SystemExit(f"{path} differs from the captures")
