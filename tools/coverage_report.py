"""Reconcile experiments 45–47 and report per-pass changes on each CPU."""
from argparse import ArgumentParser
import json
from pathlib import Path
from statistics import median

from coverage_bench import BIN, CASES, LONG, PIN, ROOT


def read(path):
    return json.loads(path.read_text())


def validate(folder):
    def load(key):
        return read(folder / f"coverage-{key}.json")

    prior = ROOT / "results/prune"
    maps = load("maps")
    old = read(prior / "prune-maps.json")
    assert maps["version"] == old["version"] == "1.104.1"
    assert maps["errors"] == old["errors"] and maps["axes"] == 24 and maps["combinations"] == 72
    assert set(maps["sha256"]) == (set(old["sha256"]) - {"conflicts.scss"}) | {"parents.scss"}
    for name, styles in maps["sha256"].items():
        if name in old["sha256"]:
            assert styles == old["sha256"][name]
        assert set(styles) == {"expanded", "compressed"}
        for row in styles.values():
            assert set(row) == {"css", "mappings"} and all(len(bytes.fromhex(d)) == 32 for d in row.values())

    for prefix in ("", "timed-"):
        spec = load(prefix + "spec")
        baseline = read(prior / f"prune-{prefix}spec.json")
        assert spec["pin"] == baseline["pin"] and spec["cases"] == 13841
        assert spec["engines"] == ["base", "borrowed", "names"] and spec["base"] == baseline["base"]
        errors = load(prefix + "overflow")
        assert errors["version"] == maps["version"]
        for d in spec["differences"]:
            assert d["kind"] == "overflow" and d["case"] in errors["results"] and d["old"] != d["new"]
            print(prefix + "spec", d["mode"], d["case"], d["style"], d["old"], d["new"])
        print(prefix + "spec", spec["cases"], "cases,", len(spec["differences"]), "location differences")

    counts = load("counts")
    prev = read(prior / "prune-counts.json")["cases"]
    detail = read(ROOT / "results/profile46/profile46-extend-9.json")["cases"]
    assert counts["inputs"] == 184
    assert set(counts["cases"]) == {n.removesuffix("-c") for n in CASES} | {"chains", "parents", "extend_guards"}
    for name, styles in counts["cases"].items():
        assert styles["expanded"]["details"] == styles["compressed"]["details"]
        for style, row in styles.items():
            meters = row["meters"]
            assert tuple(meters) == tuple(BIN)
            assert all(v["calls"] == meters["stream"]["calls"] for v in meters.values())
            if name in prev:
                sample = prev[name][style]["meters"]["stream"]
                assert sample["calls"] == meters["stream"]["calls"]
                if folder.resolve() == (ROOT / "results/coverage").resolve():
                    assert sample["total"] == meters["stream"]["total"]
                    assert sample["phases"]["extend"] == meters["stream"]["extend"]
            for step in ("complex_is_superselector", "complex_specificity"):
                a, b = (row["details"][mode][step] for mode in ("borrowed", "names"))
                assert a["calls"] == b["calls"]
                if name in detail:
                    base = detail[name]["details"][style]
                    assert base["calls"][step] == a["calls"]
                    if style == "expanded":
                        print(name, step, a["calls"], "calls, allocations", base["costs"][step]["alloc"],
                              a["costs"]["alloc"], b["costs"]["alloc"])
            if style == "expanded":
                for field in ("alloc", "bytes"):
                    x, y, z = (v["total"][field] for v in meters.values())
                    print(name, field, x, y, z, "saved %.2f%% / %.2f%%" % (100*(1-y/x), 100*(1-z/x)))
    return counts["cases"], {kind: [load(kind), load(kind + "-confirm")] for kind in ("time", "long")}


def measures(cases, runs, sizes):
    assert runs[0]["cpu"] != runs[1]["cpu"]
    assert len({(r["rustc"], r["rounds"]) for r in runs}) == 1
    rows = {}
    for run, order in zip(runs, (list(sizes), list(reversed(sizes))), strict=True):
        assert run["pin"] == PIN and list(run["cases"]) == order
        for name, data in run["cases"].items():
            assert data["iterations"] == sizes[name]
            records = data["samples"]
            stock = sizes is CASES and name in LONG
            assert set(records) == set(BIN) | ({"stock"} if stock else set())
            for samples in records.values():
                assert len(samples) == 2 * run["rounds"] > 0
                assert all(set(s) == {"us", "cycles", "instructions"} and min(s.values()) > 0 for s in samples)
            key = name.removesuffix("-c")
            style = "compressed" if name.endswith("-c") else "expanded"
            meters = cases[key][style]["meters"]
            results = rows.setdefault(name, {}).setdefault(run["cpu"], {})
            for mode in ("borrowed", "names"):
                result = results[mode] = {}
                for field in ("alloc", "bytes"):
                    result[field] = 1 - meters[mode]["total"][field] / meters["stream"]["total"][field]
                for event in ("instructions", "cycles", "us"):
                    ratios = [a[event]/b[event] for a, b in zip(records["stream"], records[mode], strict=True)]
                    result[event] = median([1 - 1/r for r in ratios])
                    result[event + "_ratio"] = median(ratios)
                    result[event + "_wins"] = sum(r > 1 for r in ratios)
                    if stock:
                        result["stock_" + event] = median(a[event]/b[event] for a, b in
                                                         zip(records["stock"], records[mode], strict=True))
                print(run["cpu"], name, mode, "insn %+.3f%% cycles %.3fx (%d) wall %.3fx (%d)" %
                      (100*result["instructions"], result["cycles_ratio"], result["cycles_wins"],
                       result["us_ratio"], result["us_wins"]),
                      "stock cy %.3fx wall %.3fx" % (result["stock_cycles"], result["stock_us"]) if stock else "")
    return rows


def report(folder):
    cases, batches = validate(folder)
    runs = batches["time"]
    assert [(r["cpu"], r["rounds"], r["rustc"]) for r in runs] == [
        (r["cpu"], r["rounds"], r["rustc"]) for r in batches["long"]]
    rows = measures(cases, runs, CASES)
    print("Long batches")
    long = measures(cases, batches["long"], LONG)
    template = (ROOT / "coverage/results.html").read_text()
    return template.replace("__RESULTS__", json.dumps(dict(short=rows, long=long, passes=2*runs[0]["rounds"]), allow_nan=False))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/coverage")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    html = report(args.folder)
    path = args.folder / "comparison.html"
    if args.write:
        path.write_text(html)
    elif html != path.read_text():
        raise SystemExit(f"{path} differs from the captures")
