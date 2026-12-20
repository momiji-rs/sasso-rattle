"""Check unit traces, cache accounting, and ordinary and timed diagnostics."""
from argparse import ArgumentParser
from collections import Counter
from itertools import product
import json
from pathlib import Path

from reads_report import read, timing
from units_bench import BIN, CASES, LONG, MODES, ROOT
from units_matrix import sources, digest


def validate(folder):
    def load(key):
        return read(folder / f"units-{key}.json")

    prior = ROOT / "results/branch"
    for prefix in ("", "timed-"):
        spec = load(prefix + "spec")
        old = read(prior / f"branch-{prefix}spec.json")
        assert spec["pin"] == old["pin"] and spec["cases"] == 13841
        assert spec["engines"] == ["base", *MODES] and spec["base"] == old["base"]
        assert load(prefix + "overflow") == read(prior / f"branch-{prefix}overflow.json")
        if prefix:
            assert not spec["differences"]
        else:
            cases = {f"libsass-todo-issues/issue_{i}" for i in (221260, 221262, 221264, 221292)}
            changes = spec["differences"]
            assert len(changes) == 24
            assert {(c["mode"], c["case"], c["style"]) for c in changes} == set(
                product(MODES, cases, ("expanded", "compressed")))
            for c in changes:
                assert c["kind"] == "overflow" and c["old"][0] == c["new"][0] == 1
                assert c["old"][1] != c["new"][1]

    maps = load("maps")
    old = read(prior / "branch-maps.json")
    assert maps["version"] == old["version"] == "1.104.1"
    assert maps["errors"] == old["errors"] and maps["combinations"] == 72
    assert set(maps["sha256"]) == {"matrix.scss", "guards.scss", "weave.scss", "parse.scss",
                                  "bindings.scss", "repeated_kernel.scss"}
    for name, styles in maps["sha256"].items():
        if name in old["sha256"]:
            assert styles == old["sha256"][name]
        assert set(styles) == {"expanded", "compressed"}
        for row in styles.values():
            assert set(row) == {"css", "mappings"} and all(len(bytes.fromhex(h)) == 32 for h in row.values())

    matrix = load("matrix")
    assert set(matrix) == set(dict(sources()))
    for name, source in sources():
        row = matrix[name]
        assert row["source"] == digest(source.encode())
        for style in ("expanded", "compressed"):
            assert len(bytes.fromhex(row[style]["css"])) == 32
            counts = row[style]["counts"]
            if name == "units":
                assert counts["tags"] == dict(accepted=144, replayed=96)
            if name == "capacity":
                assert counts["reuse"]["affine"] == 257 and counts["computed"]["affine"] == 345
                assert counts["tags"]["replayed"] == 1
            if name == "fuel":
                assert counts["attempt"] == dict(miss=1, ok=1)

    counts = load("counts")
    assert counts["inputs"] == 208
    assert set(counts["cases"]) == {k.removesuffix("-c") for k in CASES}
    before = read(prior / "branch-counts.json")["cases"]
    for name, styles in counts["cases"].items():
        assert set(styles) == {"expanded", "compressed"}
        for style, records in styles.items():
            assert tuple(records) == tuple(BIN)
            joined, loops, reuse, both = records.values()
            if name in before:
                assert joined["calls"] == before[name][style]["joined"]["calls"]
            for row in records.values():
                assert row.get("divide") == joined.get("divide")
                completed = sum(sum(table.values()) for table in row.get("loop", {}).values())
                replayed = row.get("tags", {}).get("replayed", 0)
                assert completed + replayed == row.get("attempt", {}).get("ok", 0)
            assert loops["calls"] == reuse["calls"] == both["calls"]
            assert loops.get("attempt") == reuse.get("attempt") == both.get("attempt")
            assert reuse == {k: v for k, v in both.items() if k not in ("computed", "reuse")}
            if name == "bootstrap":
                routes = Counter()
                for key, count in joined["divide"].items():
                    file, route, *args = key.split(":")
                    assert file in ("_functions.scss", "_rfs.scss") and len(args) == 2
                    routes[route] += count
                assert routes == dict(call=356, leaf=1351, slow=59)
                assert both["computed"]["divide"] + both["reuse"]["divide"] == routes["call"] + routes["leaf"]
                assert both["tags"] == dict(accepted=57, replayed=43)
                assert both["reuse"]["divide"] == 1456
                assert joined["calls"]["owned"] - loops["calls"]["owned"] == 43225
                assert sum(loops["loop"]["native"].values()) == 58
            if name == "decimal":
                assert both["tags"] == dict(accepted=96, replayed=95)
            if name == "repeated_kernel":
                assert both["computed"]["steps"] == 1 and both["reuse"]["steps"] == 511
            if name == "scalar":
                assert both["computed"]["affine"] == 10000 and "reuse" not in both
    return counts["cases"]


def report(folder):
    cases = validate(folder)
    colors = read(folder / "units-colors.json")
    assert set(colors) == {"bootstrap", "bulma"}
    for name, styles in colors.items():
        assert set(styles) == {"expanded", "compressed"}
        assert styles["expanded"] == styles["compressed"]
        for style, groups in styles.items():
            for group in groups.values():
                assert "first" in group and set(group) <= {"first", "repeat"}
                for item in group.values():
                    assert 0 < item["calls"] <= item["visits"] <= cases[name][style]["loops"]["calls"]["owned"]
    luminance = colors["bootstrap"]["expanded"]["luminance"]
    assert luminance["first"] == dict(calls=58, visits=3578)
    assert luminance["repeat"] == dict(calls=240, visits=14640)
    assert colors["bulma"]["expanded"]["bulmaColorBrightness"]["repeat"] == dict(calls=53, visits=2544)
    runs = {}
    for kind, sizes in (("time", CASES), ("long", LONG)):
        _, n = timing(folder, kind, sizes, "units", "joined", tuple(BIN)[1:], LONG)
        assert n == 8
        runs[kind] = {}
        for suffix in ("", "-confirm"):
            data = read(folder / f"units-{kind}{suffix}.json")
            runs[kind][data["cpu"]] = data["cases"]
    assert set(runs["time"]) == set(runs["long"])
    template = (ROOT / "units/results.html").read_text()
    payload = json.dumps(dict(cases=cases, runs=runs, colors=colors), allow_nan=False)
    return template.replace("__RESULTS__", payload.replace("<", r"\u003c"))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/units")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    html = report(args.folder)
    path = args.folder / "units.html"
    if args.write:
        path.write_text(html)
    elif html != path.read_text():
        raise SystemExit(f"{path} differs from the captures")
