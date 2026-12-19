"""Reconcile nested samples and allocation counters and rebuild the offline comparison."""
from argparse import ArgumentParser
import json
from pathlib import Path
from statistics import median

from profile32_report import EVAL, METRICS, ROOT, VERSIONS, owners, profiles, read

PUBLISHED = ROOT / "results/profile38"
PARTS = {
    "Apply and combine selectors": ("extend_selectors", "extend_complex_breaks", "extend_list_batch"),
    "Parse selector lists": ("parse_list",),
    "Check media conflicts": ("first_media_error",),
    "Build extension plans": ("build_extend_plan",),
    "Check and cache rule lists": ("extend_selector_list",),
    "Traverse scopes and other work": ("rewrite_nodes_scoped", "rewrite_with_scopes", "rank_for",
                                       "rewrite_nodes", "other"),
}


def overhead(samples, candidate, metric):
    base = median(s[metric] for s in samples["stack"])
    return 100 * (median(s[metric] for s in samples[candidate]) / base - 1)


def focus(data, name, metric):
    if name not in data["cases"]:
        return {}
    both = {}
    for version in VERSIONS:
        rec = data["cases"][name][version]
        s = rec["events"][metric]
        assert s["rooted"] == sum(s["marked"].values()) >= 1500
        assert 0.9 <= s["rooted"] / s["samples"] <= 1
        assert set(s["marked"]) <= set(data["names"]) | {"other"}
        assert len(rec["samples"]["stack"]) == len(rec["samples"]["marked"]) > 0
        both[version] = {data["names"][k]: count / s["rooted"] for k, count in s["marked"].items()
                         if k != "other"}
        print("  marker", version, "overhead %+.3f%%" % overhead(rec["samples"], "marked", metric),
              {k: round(100 * n, 2) for k, n in both[version].items()})
    return both


def detail(data, name, metric, traffic, parts=PARTS):
    if name not in data["cases"]:
        return {}
    rec = data["cases"][name]
    samples = rec["events"][metric]
    assert set(rec["samples"]) == {"stack", "detail"}
    assert all(len(rows) == 2 * data["rounds"] for rows in rec["samples"].values())
    assert samples["rooted"] >= 1500 and 0.9 <= samples["rooted"] / samples["samples"] <= 1
    assert sum(samples["sections"].values()) == samples["extend"] > 0
    keys = sum(parts.values(), ())
    assert len(set(keys)) == len(keys)
    assert set(samples["sections"]) <= set(keys)
    for style in ("expanded", "compressed"):
        meta = rec["details"][style]
        assert set(meta["costs"]) == set(keys) == set(meta["calls"]) | {"other"}
        totals = traffic[style]["after"]["by_phase"]["extend"]
        for field, value in totals.items():
            assert sum(row[field] for row in meta["costs"].values()) == value
    costs = rec["details"]["expanded"]["costs"]
    sections = {}
    for label, steps in parts.items():
        n = sum(samples["sections"].get(s, 0) for s in steps)
        sections[label] = dict(share=n / samples["extend"], full=n / samples["rooted"],
                               alloc=sum(costs[k]["alloc"] for k in steps),
                               size=sum(costs[k]["bytes"] for k in steps))
    print(data["cpu"], name, metric, "detail overhead %+.3f%%" % overhead(rec["samples"], "detail", metric),
          "within / total / alloc", [(round(100*r["share"], 2), round(100*r["full"], 2), r["alloc"])
                                    for r in sections.values()])
    return sections


def render(folder):
    ranks = owners(folder, "profile38", "profile32")
    output = profiles(folder, ranks, "profile38", focus)
    traffic = read(folder / "profile38-traffic.json")
    prior = read(ROOT / "results/profile32/profile32-owners.json")
    for name, rows in read(folder / "profile38-owners.json").items():
        assert prior[name]["after"] == rows["before"]
    seen = {}
    for cpu in output["bootstrap"]:
        data = read(folder / f"profile38-extend-{cpu}.json")
        assert data["cpu"] == cpu and data["period"] == 180001
        assert set(data["cases"]) == {"bootstrap", "bulma", "extend_heavy"}
        for name, rec in data["cases"].items():
            assert rec["details"] == seen.setdefault(name, rec["details"])
            for metric in METRICS:
                row = output[name][cpu][metric]
                row["sections"] = detail(data, name, metric, traffic["cases"][name])
    payload = json.dumps(dict(cases=output, evaluator=EVAL, ranks=ranks), allow_nan=False).replace("<", r"\u003c")
    html = (ROOT / "hotspots/model.html").read_text()
    html = html.replace("EXPERIMENT 27", "EXPERIMENT 38").replace("experiment 26", "experiment 37")
    for prefix in ("Experiment", "Exp."):
        html = html.replace(prefix + " 26", prefix + " 37").replace(prefix + " 20", prefix + " 30")
    html = html.replace("__CAPTURES__", payload)
    return html.replace("</html>", (ROOT / "profile38/details.html").read_text() + "</html>")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=PUBLISHED)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    html = render(args.folder)
    dest = args.folder / "model.html"
    if args.write:
        dest.write_text(html)
    elif html != dest.read_text():
        raise SystemExit(f"{dest} differs from the captures")
