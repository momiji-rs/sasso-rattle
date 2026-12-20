"""Reconcile branch counts and replay the independent full compile benchmarks."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path

from reads_report import read, timing
from truth_bench import BIN, CASES, LONG, MODES, ROOT
from truth_matrix import digest, ERRORS, matrix, VALUES


def branches(row):
    # Indices 0 and 1 classify the left operand by whether the right ran.
    # Index 2 counts only right operands which were actually evaluated.
    events = Counter()
    for context in ("predicate", "value"):
        choices = Counter()
        operands = Counter()
        for name, counts in row["counters"].get(context, {}).items():
            for index, count in counts.items():
                assert count > 0 and index in {"0", "1", "2"}
                events[name, index] += count
                if name in ("and", "or"):
                    assert index != "2"
                    choices[index] += count
                else:
                    operands[index] += count
        assert choices["0"] == operands["0"]
        assert choices["1"] == operands["1"] == operands["2"]
    return events


def validate(folder):
    def load(key):
        return read(folder / f"truth-{key}.json")

    prior = ROOT / "results/chains"
    for prefix in ("", "timed-"):
        spec = load(prefix + "spec")
        old = read(prior / f"chains-{prefix}spec.json")
        assert spec["pin"] == old["pin"] and spec["cases"] == 13841
        assert spec["engines"] == ["base", *MODES] and spec["base"] == old["base"]
        assert not spec["differences"]
        assert load(prefix + "overflow") == read(prior / f"chains-{prefix}overflow.json")

    maps = load("maps")
    old = read(prior / "chains-maps.json")
    assert maps["version"] == old["version"] == "1.104.1"
    assert maps["errors"] == old["errors"] and maps["combinations"] == 72
    assert set(maps["sha256"]) == {"matrix.scss", "guards.scss", "weave.scss", "parse.scss",
                                  "conditions.scss", "selection.scss", "logic.scss"}
    for name, styles in maps["sha256"].items():
        if name in old["sha256"]:
            assert styles == old["sha256"][name]
        assert set(styles) == {"expanded", "compressed"}
        for row in styles.values():
            assert set(row) == {"css", "mappings"} and all(len(bytes.fromhex(h)) == 32 for h in row.values())

    pairs = load("matrix")
    assert pairs["pairs"] == len(VALUES)**2 and pairs["source"] == digest(matrix().encode())
    assert set(pairs["errors"]) == set(ERRORS)
    for results in pairs["errors"].values():
        expanded, compressed = results
        assert expanded == compressed and expanded[0] and min(expanded[1:]) > 0
    assert all(len(bytes.fromhex(pairs[style])) == 32 for style in ("expanded", "compressed"))

    counts = load("counts")
    assert counts["inputs"] == 201
    assert set(counts["cases"]) == {k.removesuffix("-c") for k in CASES}
    before = read(prior / "chains-counts.json")["cases"]
    for name, styles in counts["cases"].items():
        assert set(styles) == {"expanded", "compressed"}
        for style, records in styles.items():
            assert tuple(records) == tuple(BIN)
            joined, predicate, group, select = records.values()
            if name in before:
                for key in ("total", "phases", "entries"):
                    assert joined[key] == before[name][style]["joined"][key]
            original = branches(joined)
            for rec in records.values():
                for field, n in rec["total"].items():
                    assert n == sum(t[field] for t in rec["traffic"].values())
                assert rec["total"] == joined["total"]
                assert branches(rec) == original
                assert rec["entries"]["call_function"] == joined["entries"]["call_function"]
                assert rec["entries"]["run_mixin"] == joined["entries"]["run_mixin"]
            for key in ("test", "predicate", "value"):
                assert group["counters"].get(key) == select["counters"].get(key)
            if name in ("bootstrap", "bulma", "conditions", "selection"):
                def clones(rec):
                    return sum(sum(row.values()) for row in rec["phases"].values())
                for rec in records.values():
                    borrows = rec["counters"].get("borrow", {})
                    saved = sum(borrows.get("test", {}).values()) + borrows.get("select", {}).get("0", 0)
                    assert clones(joined) - clones(rec) == saved
            if name == "bootstrap":
                assert "value" not in group["counters"]
                assert sum(original[op, "0"] for op in ("and", "or")) == 3196
                assert sum(original[op, i] for op in ("and", "or") for i in ("0", "1")) == 6022
            if name == "selection":
                assert select["counters"]["borrow"]["select"]["0"] == 8192
    plans = load("plans")
    assert set(plans) == {"bootstrap", "bulma", "fontawesome"}
    for name, styles in plans.items():
        assert set(styles) == {"expanded", "compressed"}
        for style, decisions in styles.items():
            tests = counts["cases"][name][style]["group"]["counters"]["test"]
            assert set(decisions) == {"plan", "general"}
            categories = Counter()
            for shapes in decisions.values():
                for key, n in shapes.items():
                    op, left, right = key.split(":")
                    assert n > 0 and left and right and op not in ("And", "Or")
                    categories["equality" if op in ("Eq", "Neq") else "binary"] += n
            for kind in ("binary", "equality"):
                assert categories[kind] == tests[kind]["0"]
    return counts["cases"]


def report(folder):
    cases = validate(folder)
    runs = {}
    for kind, sizes in (("time", CASES), ("long", LONG)):
        _, n = timing(folder, kind, sizes, "truth", "joined", MODES, LONG)
        assert n == 8
        runs[kind] = {}
        for suffix in ("", "-confirm"):
            data = read(folder / f"truth-{kind}{suffix}.json")
            runs[kind][data["cpu"]] = data["cases"]
    assert set(runs["time"]) == set(runs["long"])
    template = (ROOT / "truth/results.html").read_text()
    payload = json.dumps(dict(cases=cases, runs=runs), allow_nan=False)
    return template.replace("__RESULTS__", payload.replace("<", r"\u003c"))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/truth")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    html = report(args.folder)
    path = args.folder / "truth.html"
    if args.write:
        path.write_text(html)
    elif html != path.read_text():
        raise SystemExit(f"{path} differs from the captures")
