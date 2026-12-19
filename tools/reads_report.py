"""Validate the variable-read census and rebuild the offline comparison."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
from statistics import median

from coverage_report import read
from prepare import PIN, ROOT
from reads_bench import BIN, CASES, LONG, MODES


def total(row, group):
    return sum(row.get(group, {}).values())


def check_census(row):
    assert total(row, "read") == total(row, "read_type") == total(row, "route")
    assert total(row, "fallback") + total(row, "plan") == row["visit"].get("binary", 0)
    clones = Counter(row.get("other", {}))
    for site in row.get("read", {}):
        clones.update(row.get(site, {}))
    assert clones == row.get("clone", {})


def validate(folder):
    def load(key):
        return read(folder / f"reads-{key}.json")

    prior = ROOT / "results/coverage"
    maps = load("maps")
    old = read(prior / "coverage-maps.json")
    assert maps["version"] == old["version"] == "1.104.1"
    assert maps["errors"] == old["errors"] and maps["combinations"] == 72
    assert set(maps["sha256"]) == {"matrix.scss", "guards.scss", "weave.scss", "parse.scss",
                                  "bindings.scss", "raw.scss", "values.scss"}
    for name, styles in maps["sha256"].items():
        if name in old["sha256"]:
            assert styles == old["sha256"][name]
        assert set(styles) == {"expanded", "compressed"}
        for row in styles.values():
            assert set(row) == {"css", "mappings"} and all(len(bytes.fromhex(h)) == 32 for h in row.values())

    for prefix in ("", "timed-"):
        spec = load(prefix + "spec")
        baseline = read(prior / f"coverage-{prefix}spec.json")
        assert spec["pin"] == baseline["pin"] and spec["cases"] == 13841
        assert spec["engines"] == ["base", *MODES] and spec["base"] == baseline["base"]
        assert load(prefix + "overflow")["version"] == maps["version"]
        assert not spec["differences"]

    counts, sharing = load("counts"), load("sharing")
    old = read(prior / "coverage-counts.json")["cases"]
    assert counts["inputs"] == 185
    cases = counts["cases"]
    assert set(cases) == set(sharing) == {k.removesuffix("-c") for k in CASES} | {
        "read_bindings", "splice_values", "splice_nested"}
    for name, styles in cases.items():
        assert set(styles) == {"expanded", "compressed"}
        for style, records in styles.items():
            assert tuple(records) == tuple(BIN)
            before, project, cold, text = records.values()
            for rec in records.values():
                check_census(rec)
            if name in old:
                assert total(before, "visit") == old[name][style]["meters"]["names"]["calls"]["eval_expr_inner"]
            assert project == cold
            assert before["visit"] == project["visit"]
            assert before.get("read") == project.get("read")
            hits = text.get("string", {}).get("hit", 0)
            retry = text.get("string", {}).get("retry", 0)
            assert hits == sum(sharing[name][style].values())
            assert hits == total(project, "visit") - total(text, "visit")
            assert hits == total(project, "clone") - total(text, "clone")
            assert retry == total(text, "read") - total(project, "read")
            if style == "expanded":
                print(name, "visits, reads, clones, strip, hit, retry",
                      *[tuple(total(r, k) for r in (before, project, text)) for k in
                        ("visit", "read", "clone", "strip")], hits, retry, sharing[name][style])
    assert cases["read_bindings"]["expanded"]["names"]["strip"]["slash"] > 0
    phases = load("phases")
    assert set(phases) == {"bootstrap", "bulma", "fontawesome", "large"}
    for name, data in phases.items():
        assert set(data) == {"expanded", "compressed"}
        for style, records in data.items():
            combined = Counter()
            for row in records.values():
                combined.update(row)
            assert combined == cases[name][style]["names"]["clone"]
    return cases, sharing, phases


def timing(folder, kind, sizes, label="reads", baseline="names", variants=MODES, extended=LONG):
    runs = [read(folder / f"{label}-{kind}{suffix}.json") for suffix in ("", "-confirm")]
    assert runs[0]["cpu"] != runs[1]["cpu"]
    assert len({(r["rustc"], r["rounds"]) for r in runs}) == 1
    rows = {}
    for run, order in zip(runs, (list(sizes), list(reversed(sizes))), strict=True):
        assert run["pin"] == PIN and list(run["cases"]) == order
        for name, data in run["cases"].items():
            assert data["iterations"] == sizes[name]
            stock = kind == "time" and name in extended
            records = data["samples"]
            assert set(records) == {baseline, *variants} | ({"stock"} if stock else set())
            for samples in records.values():
                assert len(samples) == 2 * run["rounds"] > 0
                assert all(set(s) == {"us", "cycles", "instructions"} and min(s.values()) > 0 for s in samples)
            results = rows.setdefault(name, {}).setdefault(run["cpu"], {})
            for mode in variants:
                result = results[mode] = {}
                for event in ("instructions", "cycles", "us"):
                    ratios = [a[event]/b[event] for a, b in zip(records[baseline], records[mode], strict=True)]
                    result[event] = median([1 - 1/r for r in ratios])
                    result[event + "_ratio"] = median(ratios)
                    result[event + "_wins"] = sum(r > 1 for r in ratios)
                    if stock:
                        result["stock_" + event] = median(a[event]/b[event] for a, b in
                                                         zip(records["stock"], records[mode], strict=True))
                print(run["cpu"], name, mode, "saved %+.3f%% cycles %.3fx (%d) wall %.3fx (%d)" %
                      (100*result["instructions"], result["cycles_ratio"], result["cycles_wins"],
                       result["us_ratio"], result["us_wins"]),
                      "stock cy %.3fx wall %.3fx" % (result["stock_cycles"], result["stock_us"]) if stock else "")
    return rows, runs[0]["rounds"] * 2


def report(folder):
    cases, sharing, phases = validate(folder)
    rows, passes = timing(folder, "time", CASES)
    print("Long batches")
    long, n = timing(folder, "long", LONG)
    assert passes == n and list(rows["bootstrap"]) == list(long["bootstrap"])
    template = (ROOT / "reads/results.html").read_text()
    payload = json.dumps(dict(cases=cases, sharing=sharing, phases=phases, rows=rows, long=long, passes=passes), allow_nan=False)
    return template.replace("__RESULTS__", payload.replace("<", r"\u003c"))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/reads")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    html = report(args.folder)
    path = args.folder / "reads.html"
    if args.write:
        path.write_text(html)
    elif html != path.read_text():
        raise SystemExit(f"{path} differs from the captures")
