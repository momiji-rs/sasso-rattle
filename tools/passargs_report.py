"""Reconcile per-operation clones with phase totals and replay the paired runs."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
from statistics import median

from passargs_bench import BIN, CASES, LONG, MODES, ROOT
from reads_report import read, timing


def validate(folder):
    def load(key):
        return read(folder / f"passargs-{key}.json")

    prior = ROOT / "results/callcost"
    maps = load("maps")
    old = read(prior / "callcost-maps.json")
    assert maps["version"] == old["version"] == "1.104.1"
    assert maps["errors"] == old["errors"] and maps["combinations"] == 72
    assert set(maps["sha256"]) == {"matrix.scss", "guards.scss", "weave.scss", "parse.scss",
                                  "arity.scss", "members.scss"}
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
        moved = {221260: (725, 685), 221262: (553, 530), 221264: (752, 712), 221292: (552, 529)}
        assert spec["differences"] == ([] if prefix else [
            dict(mode="member", case=f"libsass-todo-issues/issue_{case}", style=style,
                 kind="overflow", old=[1, before], new=[1, after])
            for case, (before, after) in moved.items() for style in ("expanded", "compressed")])

    data = load("counts")
    assert data["inputs"] == 196
    assert set(data["cases"]) == {k.removesuffix("-c") for k in CASES} | {"pass_arity", "pass_members", "plans_guard"}
    prior_cases = read(ROOT / "results/writeidx/writeidx-counts.json")["cases"]
    for name, styles in data["cases"].items():
        assert set(styles) == {"expanded", "compressed"}
        for style, records in styles.items():
            assert tuple(records) == tuple(BIN)
            cold, views, member = records.values()
            if name in prior_cases:
                old = prior_cases[name][style]["cold"]
                assert cold["phases"] == old["phases"] and cold["total"] == old["total"]
            for mode, rec in records.items():
                for key in ("calls", "frames", "entries"):
                    assert rec[key] == cold[key]
                for label, method in (("fn", "call_function"), ("mixin", "run_mixin"), ("include", "exec_include")):
                    assert sum(n for k, n in rec["calls"].items() if k.startswith(label + ":")) == rec["entries"][method]
                assert all(n <= rec["calls"][k] for k, n in rec["frames"].items())
                assert sum(rec["frames"].values()) <= rec["entries"]["enter_callable"] == rec["entries"]["leave_callable"]
                for phase in ("functions", "mixins"):
                    totals = Counter()
                    for site, row in rec["sites"].get(phase, {}).items():
                        call, region = site.rsplit("@", 1)
                        assert call in rec["calls"]
                        if mode != "cold":
                            assert region not in ("gather", "output")
                        totals.update(row)
                    assert totals == rec["phases"].get(phase, {})
                assert all(values == cold["phases"].get(phase, {}) for phase, values in rec["phases"].items()
                           if phase not in ("functions", "mixins"))
            if name in ("bootstrap", "fontawesome", "large"):
                assert cold == views == member
            if name in ("bulma", "direct_helpers"):
                def strings(rec):
                    return sum(rec["phases"].get(k, {}).get("string", 0) for k in ("functions", "mixins"))
                expected = [53198, 17474, 0] if name == "bulma" else [18000, 9000, 0]
                assert [strings(r) for r in records.values()] == expected
            if name in ("batch", "plans_compose", "plans_each", "bulma", "direct_helpers"):
                assert cold["total"]["bytes"] > views["total"]["bytes"] == member["total"]["bytes"]
            if name == "pass_members":
                assert member["phases"]["functions"]["string"] == 2
    return data["cases"]


def report(folder):
    cases = validate(folder)
    runs = {}
    for kind, sizes in (("time", CASES), ("long", LONG)):
        _, n = timing(folder, kind, sizes, "passargs", "cold", tuple(BIN)[1:], LONG)
        assert n == 8
        runs[kind] = {}
        for suffix in ("", "-confirm"):
            data = read(folder / f"passargs-{kind}{suffix}.json")
            runs[kind][data["cpu"]] = data["cases"]
            for key, row in data["cases"].items():
                samples = row["samples"]
                for base, after in (("views", "member"),):
                    ratios = [median(a[event] / b[event] for a, b in zip(samples[base], samples[after], strict=True))
                              for event in ("instructions", "cycles", "us")]
                    print(kind, data["cpu"], key, base, after, *(round(v, 4) for v in ratios))
    assert set(runs["time"]) == set(runs["long"])
    template = (ROOT / "passargs/results.html").read_text()
    payload = json.dumps(dict(cases=cases, runs=runs), allow_nan=False)
    return template.replace("__RESULTS__", payload.replace("<", r"\u003c"))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/passargs")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    html = report(args.folder)
    path = args.folder / "passargs.html"
    if args.write:
        path.write_text(html)
    elif html != path.read_text():
        raise SystemExit(f"{path} differs from the captures")
