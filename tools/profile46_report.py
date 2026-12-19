"""Reconcile nested samples and allocation counters and rebuild the offline comparison."""
from argparse import ArgumentParser
import json
from pathlib import Path

from audit_model import EVAL, GROUPS, ROOT
from profile32_report import METRICS, VERSIONS, owners, profiles, read
from profile38_report import detail, focus

PUBLISHED = ROOT / "results/profile46"
PARTS = {
    "Apply and combine selectors": ("extend_selectors", "extend_complex_breaks", "extend_list_batch",
                                    "extend_to_fixpoint_inner", "extend_component"),
    "Specificity": ("complex_specificity",),
    "Superselector checks": ("complex_is_superselector",),
    "Other trimming work": ("trim_breaks",),
    "Parse selector lists": ("parse_list",),
    "Check media conflicts": ("first_media_error",),
    "Build extension plans": ("build_extend_plan", "expand_extensions"),
    "Check and cache rule lists": ("extend_selector_list",),
    "Traverse scopes and other work": ("rewrite_nodes_scoped", "rewrite_with_scopes", "rank_for",
                                       "rewrite_nodes", "other"),
}


def trimming(folder, names):
    previous = read(ROOT / "results/prune/prune-counts.json")["cases"]
    data = read(folder / "profile46-trim.json")
    assert set(data) == set(names) | {"matrix", "chains", "weave", "extend_guards", "prune_product", "prune_flags"}
    result = {}
    for name, styles in data.items():
        hist = styles["expanded"]
        assert hist == styles["compressed"]
        if name in previous:
            old = previous[name]["expanded"]["previous"]
            assert {k.replace("input", "lists"): n for k, n in old.items() if k.startswith("trim.input/")} == {
                k: n for k, n in hist.items() if k.startswith("trim.lists/")}
        counts = {key: hist.get(f"trim.{key}/0", 0) for key in
                  ("specificity", "distinct", "coverage", "covered", "original_eq", "original_drop")}
        assert counts["specificity"] >= counts["coverage"] >= counts["covered"] >= 0
        assert counts["specificity"] >= counts["distinct"] >= 0
        assert counts["original_eq"] >= counts["original_drop"] >= 0
        result[name] = counts
    assert result["extend_guards"]["covered"] > 0
    return result


def allocations(traffic):
    return {name: {v: {label: sum(styles["expanded"][v]["by_phase"][k]["alloc"] for k in keys)
                       for label, keys in GROUPS.items()} for v in VERSIONS}
            for name, styles in traffic["cases"].items()}


def render(folder):
    ranks = owners(folder, "profile46", "profile38")
    output = profiles(folder, ranks, "profile46", focus)
    traffic = read(folder / "profile46-traffic.json")
    trim = trimming(folder, ranks)
    prior = read(ROOT / "results/profile38/profile38-owners.json")
    for name, rows in read(folder / "profile46-owners.json").items():
        assert prior[name]["after"] == rows["before"]
    seen = {}
    for cpu in output["bootstrap"]:
        data = read(folder / f"profile46-extend-{cpu}.json")
        assert data["cpu"] == cpu and data["period"] == 180001
        assert set(data["cases"]) == {"bootstrap", "bulma", "extend_heavy"}
        for name, rec in data["cases"].items():
            assert rec["details"] == seen.setdefault(name, rec["details"])
            for meta in rec["details"].values():
                calls = meta["calls"]
                assert calls["complex_specificity"] >= trim[name]["specificity"]
                assert calls["complex_is_superselector"] == trim[name]["coverage"]
            for metric in METRICS:
                row = output[name][cpu][metric]
                row["sections"] = detail(data, name, metric, traffic["cases"][name], PARTS)
    payload = json.dumps(dict(cases=output, evaluator=EVAL, ranks=ranks, trim=trim,
                              allocations=allocations(traffic)), allow_nan=False).replace("<", r"\u003c")
    html = (ROOT / "hotspots/model.html").read_text()
    html = html.replace("EXPERIMENT 27", "EXPERIMENT 46").replace("experiment 26", "experiment 45")
    for prefix in ("Experiment", "Exp."):
        html = html.replace(prefix + " 26", prefix + " 45").replace(prefix + " 20", prefix + " 37")
    html = html.replace("__CAPTURES__", payload)
    tables = (ROOT / "profile38/details.html").read_text()
    tables = tables.replace("Exp. 37", "Exp. 45").replace("Exp. 30", "Exp. 37").replace("Experiment 37", "Experiment 45")
    return html.replace("</html>", tables + (ROOT / "profile46/counts.html").read_text() + "</html>")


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
