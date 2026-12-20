"""Check direct comparison counts, conditional jumps and the published timing captures."""
from argparse import ArgumentParser
import json
from pathlib import Path

from branch_bench import BIN, CASES, LONG, MODES, ROOT
from branch_matrix import ERRORS, VALUES, matrix
from reads_report import read, timing
from writeidx_sequences import digest


def validate(folder):
    def load(key):
        return read(folder / f"branch-{key}.json")

    prior = ROOT / "results/truth"
    for prefix in ("", "timed-"):
        spec = load(prefix + "spec")
        old = read(prior / f"truth-{prefix}spec.json")
        assert spec["pin"] == old["pin"] and spec["cases"] == 13841
        assert spec["engines"] == ["base", *MODES] and spec["base"] == old["base"]
        assert not spec["differences"]
        assert load(prefix + "overflow") == read(prior / f"truth-{prefix}overflow.json")

    maps = load("maps")
    old = read(prior / "truth-maps.json")
    assert maps["version"] == old["version"] == "1.104.1"
    assert maps["errors"] == old["errors"] and maps["combinations"] == 72
    assert set(maps["sha256"]) == {"matrix.scss", "guards.scss", "weave.scss", "parse.scss",
                                  "compare.scss", "empty.scss", "effects.scss"}
    for name, styles in maps["sha256"].items():
        if name in old["sha256"]:
            assert styles == old["sha256"][name]
        assert set(styles) == {"expanded", "compressed"}
        for row in styles.values():
            assert set(row) == {"css", "mappings"} and all(len(bytes.fromhex(h)) == 32 for h in row.values())

    pairs = load("matrix")
    assert pairs["pairs"] == len(VALUES)**2 and pairs["source"] == digest(matrix().encode())
    assert set(pairs["errors"]) == set(ERRORS)
    assert pairs["compiler_columns"] == {"mixed": 17}
    assert pairs["errors"]["mixed"][0][2] == 13
    for results in pairs["errors"].values():
        expanded, compressed = results
        assert expanded == compressed and expanded[0] and min(expanded[1:]) > 0
    assert all(len(bytes.fromhex(pairs[style])) == 32 for style in ("expanded", "compressed"))

    counts = load("counts")
    assert counts["inputs"] == 204
    assert set(counts["cases"]) == {k.removesuffix("-c") for k in CASES}
    before = read(prior / "truth-counts.json")["cases"]
    plans = read(prior / "truth-plans.json")
    templates = load("inspect")
    assert set(templates) == set(plans)
    for name, styles in counts["cases"].items():
        assert set(styles) == {"expanded", "compressed"}
        for style, records in styles.items():
            assert tuple(records) == tuple(BIN)
            joined, group, literal, direct, jump, both = records.values()
            if name in before:
                for mode in ("joined", "group"):
                    old = before[name][style][mode]
                    assert sum(records[mode].get("clone", {}).values()) == sum(
                        sum(row.values()) for row in old["phases"].values())
                    assert records[mode]["calls"]["owned"] == sum(
                        sum(row.values()) for row in old["counters"]["owned"].values())
            assert direct == {k: v for k, v in jump.items() if k != "jump"}
            assert jump.get("jump") == both.get("jump")
            assert group.get("clone") == direct.get("clone")
            for a, b in ((joined, literal), (jump, both)):
                hits = b.get("branch", {}).get("empty", 0)
                assert a["calls"]["owned"] - b["calls"]["owned"] == 2 * hits
                assert sum(a.get("clone", {}).values()) - sum(b.get("clone", {}).values()) == hits
            if name in templates:
                numbers = templates[name][style]
                plan = plans[name][style]
                for op in ("Eq", "Neq"):
                    assert sum(n for key, n in numbers.items() if key.startswith(op + ":")) == (
                        plan["general"].get(f"{op}:var:template", 0))
                assert all(k.endswith(":quoted:empty") for k in numbers)
                assert sum(numbers.values()) == literal.get("branch", {}).get("empty", 0)
                for mode, extra in ((direct, 0), (both, sum(numbers.values()))):
                    b = mode["branch"]
                    assert b.get("general", 0) + extra == sum(plan["general"].values())
                    assert b.get("number", 0) + b.get("other", 0) == sum(plan["plan"].values()) + extra
                ref = before[name][style]["group"]["counters"]
                for event, index in (("skip", "0"), ("right", "1")):
                    assert jump["jump"].get(event, 0) == sum(
                        ref["predicate"].get(op, {}).get(index, 0) for op in ("and", "or"))
    fallback = load("fallback")
    assert set(fallback) == set(plans)
    for name, styles in fallback.items():
        assert set(styles) == {"expanded", "compressed"}
        for style, entries in styles.items():
            expected = counts["cases"][name][style]["both"]["branch"]["general"]
            assert sum(entries.values()) == expected
            assert all(n > 0 and len(key.split(":")) == 3 for key, n in entries.items())
    return counts["cases"], fallback


def report(folder):
    cases, fallback = validate(folder)
    runs = {}
    for kind, sizes in (("time", CASES), ("long", LONG)):
        _, n = timing(folder, kind, sizes, "branch", "joined", tuple(BIN)[1:], LONG)
        assert n == 8
        runs[kind] = {}
        for suffix in ("", "-confirm"):
            data = read(folder / f"branch-{kind}{suffix}.json")
            runs[kind][data["cpu"]] = data["cases"]
    assert set(runs["time"]) == set(runs["long"])
    template = (ROOT / "branch/results.html").read_text()
    payload = json.dumps(dict(cases=cases, runs=runs, fallback=fallback), allow_nan=False)
    return template.replace("__RESULTS__", payload.replace("<", r"\u003c"))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/branch")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    html = report(args.folder)
    path = args.folder / "branch.html"
    if args.write:
        path.write_text(html)
    elif html != path.read_text():
        raise SystemExit(f"{path} differs from the captures")
