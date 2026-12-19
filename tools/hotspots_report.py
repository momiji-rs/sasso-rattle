"""Validate the two matched profiles and generate a portable phase comparison."""
from argparse import ArgumentParser
import json
from pathlib import Path
from statistics import median

from audit_model import EVAL, GROUPS, ROOT, profile

PUBLISHED = ROOT / "results/hotspots"
VERSIONS = ("before", "after")
METRICS = ("cycles", "instructions")


def read(file):
    return json.loads(file.read_text())


def traffic(folder):
    previous = read(ROOT / "results/audit/audit-traffic.json")["cases"]
    prior = read(ROOT / "results/dimensions/dimensions-counts.json")
    data = read(folder / "hotspots-traffic.json")
    assert set(previous) == set(data["cases"])
    print(len(data["inputs"]), "inputs verified with six builds and two styles")
    reproduced = 0
    for name, styles in data["cases"].items():
        for style in ("expanded", "compressed"):
            row = styles[style]
            # File paths and allocator layouts can affect requested bytes on other hosts.
            reproduced += row["before"] == previous[name][style]["current"]
            for v in VERSIONS:
                sample = row[v]
                for field, n in sample["total"].items():
                    assert sum(p[field] for p in sample["by_phase"].values()) == n
                assert sample["calls"]["compile"] == sample["calls"]["emit"] == 1
        old, new = (styles["expanded"][v] for v in VERSIONS)
        if name in prior:
            assert new["calls"]["eval_expr_inner"] == prior[name]["single"]["calls.eval/0"]
        print(name, "expressions", old["calls"]["eval_expr_inner"], new["calls"]["eval_expr_inner"],
              "bytes", old["total"]["bytes"], new["total"]["bytes"])
    print(reproduced, "of", len(previous)*2, "counter records match experiment 21 exactly")
    if folder.resolve() == PUBLISHED.resolve():
        assert reproduced == len(previous)*2
    return data["cases"]


def selectors(folder, cases):
    data = read(folder / "hotspots-selectors.json")
    assert set(data) == set(cases)
    for name, styles in data.items():
        assert styles["expanded"] == styles["compressed"]
        for row in styles.values():
            def count(label):
                return row.get("rule." + label, 0)

            assert count("visited") == sum(count(k) for k in ("empty", "unrelated", "cached", "parse"))
            assert count("parse") == count("extend") + count("independent")
            assert count("independent") == sum(n for k, n in row.items() if k.startswith(("identical.", "normalized.")))
            assert row.get("list.identical", 0) + row.get("list.normalized", 0) <= count("independent")
            assert count("media_parse") <= count("media_check") <= count("media_visit")
        print(name, "visited", count("visited"), "parsed", count("parse"), "extended", count("extend"))


def compare(timing, trace, metric):
    def counter(key):
        return median(s[metric] for s in timing[key]["samples"])

    data = dict(stock=counter("stock"))
    for v in VERSIONS:
        p = trace[v]
        n = p["rooted"]
        assert n >= 1500 and 0.9 <= n / p["samples"] <= 1
        assert p["inclusive"]["compile"] == n
        shares = profile(p)
        data[v] = dict(total=counter(v), shares=shares, rooted=n, samples=p["samples"],
                       call_tree=p["call_tree"]/n, bindings=p["exclusive"]["bindings"]/n,
                       observer=counter(v + "_stack") / counter(v) - 1)
    return data


def render(folder):
    cases = traffic(folder)
    selectors(folder, cases)
    output = {}
    order = None
    tag = None
    for path in sorted(folder.glob("hotspots-time-*.json"), reverse=True):
        timings = read(path)
        cpu = timings["cpu"]
        stacks = read(folder / f"hotspots-stacks-{cpu}.json")
        assert stacks["cpu"] == cpu and stacks["period"] == 180001
        assert tag in (None, (timings["pin"], timings["rustc"]))
        tag = timings["pin"], timings["rustc"]
        assert set(cases) == set(timings["cases"]) == set(stacks["cases"])
        initial = list(timings["cases"])
        if order is not None:
            assert order == initial[::-1]
        order = initial
        for name, timing in timings["cases"].items():
            for values in timing.values():
                assert len(values["samples"]) == 2 * timings["rounds"]
                assert all(min(s.values()) > 0 for s in values["samples"])
            for v in VERSIONS:
                assert timing[v]["iterations"] == timing[v + "_stack"]["iterations"]
            rows = output.setdefault(name, {}).setdefault(cpu, {})
            for metric in METRICS:
                stack = stacks["cases"][name][metric + ":u"]
                row = compare(timing, stack, metric)
                rows[metric] = row
                before, after = (row[v] for v in VERSIONS)
                ratio = row["stock"]/after["total"]
                work = sum(after["shares"][p] for p in EVAL)
                print(f"{cpu} {name:14} {metric:12} stock {ratio:5.2f}x  "
                      f"before {before['total']/after['total']:5.2f}x  "
                      f"eval10 {ratio/(1-0.9*work):5.2f}x  "
                      f"eval-free {ratio/(1-work):5.2f}x")
                print("  ", " ".join(f"{p.split()[0]} {before['shares'][p]*100:.1f}"
                                    f"→{after['shares'][p]*100:.1f}" for p in GROUPS))
    assert len(output) == 6 and all(len(rows) == 2 for rows in output.values())
    payload = json.dumps(dict(cases=output, evaluator=EVAL), allow_nan=False, indent=2).replace("<", r"\u003c")
    page = (ROOT / "hotspots/model.html").read_text()
    assert page.count("__CAPTURES__") == 1
    return page.replace("__CAPTURES__", payload)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path, default=PUBLISHED)
    parser.add_argument("--write", action="store_true", help="write model.html into the capture folder")
    args = parser.parse_args()
    html = render(args.folder)
    dest = args.folder / "model.html"
    if args.write:
        dest.write_text(html)
    elif dest.read_text() != html:
        raise SystemExit(f"{dest} does not match the measurements")
