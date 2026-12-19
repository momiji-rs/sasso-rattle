"""Validate experiment 32 and render the portable phase and callable explorer."""
from argparse import ArgumentParser
from pathlib import Path
import json
from statistics import median

from hotspots_report import EVAL, GROUPS, METRICS, ROOT, VERSIONS, compare, read

PUBLISHED = ROOT / "results/profile32"


def owners(folder, label="profile32", previous="hotspots"):
    old = read(ROOT / "results" / previous / f"{previous}-traffic.json")["cases"]
    traffic = read(folder / f"{label}-traffic.json")
    counts = read(folder / f"{label}-owners.json")
    assert set(counts) == set(traffic["cases"]) == set(old)
    ranks = {}
    reproduced = 0
    for name, versions in counts.items():
        ranks[name] = {}
        for style, data in traffic["cases"][name].items():
            reproduced += old[name][style]["after"] == data["before"]
            for version, rows in versions.items():
                totals = data[version]
                calls = totals["calls"]
                for field, value in totals["total"].items():
                    assert value == sum(row[field] for row in totals["by_phase"].values())
                for tag, method in (("fn:", "call_function"), ("mixin:", "run_mixin")):
                    assert sum(r.get("frame", 0) for k, r in rows.items() if k.startswith(tag)) == calls[method]
                assert sum(r.get("body", 0) for r in rows.values()) == calls["enter_callable"]
                ordered = []
                for key, r in rows.items():
                    parts = [sum(r.get(k, {}).values()) for k in ("args", "body_expr", "outside")]
                    ordered.append(dict(name=key, visits=sum(parts), args=parts[0],
                                        frames=r.get("frame", 0), entered=r.get("body", 0)))
                assert sum(r["visits"] for r in ordered) == calls["eval_expr_inner"]
                ranks[name][version] = sorted(ordered, key=lambda x: -x["visits"])
        print(name, [(r["name"], r["visits"]) for r in ranks[name]["after"][:5]])
    print(len(traffic["inputs"]), "inputs,", reproduced, "counter records reproduced")
    if folder.resolve() == (ROOT / "results" / label).resolve():
        assert reproduced == len(old) * 2
    return ranks


def focus(summary, name, metric):
    if name not in summary["cases"]:
        return {}
    case = summary["cases"][name]
    s = case["events"][metric]
    assert s["rooted"] == sum(s["marked"].values()) >= 1500
    assert 0.9 <= s["rooted"] / s["samples"] <= 1
    expected = {"utility", "luminance", "divide"} if name == "bootstrap" else {"palette", "color"}
    assert set(s["marked"]) == expected | {"other"}
    counts = {k: median(row[metric] for row in rows) for k, rows in case["samples"].items()}
    print("  marker overhead %+.2f%%" % (100 * (counts["marked"] / counts["stack"] - 1)),
          {k: round(100 * n / s["rooted"], 2) for k, n in s["marked"].items()})
    return {summary["names"][k]: n / s["rooted"] for k, n in s["marked"].items() if k != "other"}


def profiles(folder, ranks, label, inspect):
    output = {}
    orders = []
    builds = set()
    for path in sorted(folder.glob(f"{label}-time-*.json"), reverse=True):
        t = read(path)
        cpu = t["cpu"]
        p = read(folder / f"{label}-stacks-{cpu}.json")
        f = read(folder / f"{label}-focus-{cpu}.json")
        assert cpu == p["cpu"] == f["cpu"] and p["period"] == f["period"] == 180001
        assert set(f["cases"]) == {"bootstrap", "bulma"}
        assert set(t["cases"]) == set(p["cases"]) == set(ranks)
        orders.append(list(t["cases"]))
        builds.add((t["pin"], t["rustc"]))
        for name, runs in t["cases"].items():
            for r in runs.values():
                assert len(r["samples"]) == t["rounds"] * 2 and all(min(v.values()) > 0 for v in r["samples"])
            for v in VERSIONS:
                assert runs[v]["iterations"] == runs[v + "_stack"]["iterations"]
            rows = output.setdefault(name, {}).setdefault(cpu, {})
            for metric in METRICS:
                traces = p["cases"][name][metric + ":u"]
                row = compare(runs, traces, metric)
                rows[metric] = row
                for v, trace in traces.items():
                    contexts = trace["contexts"]
                    for phase, n in trace["exclusive"].items():
                        assert sum(c[phase] for c in contexts.values()) == n
                    assert trace["rooted"] - sum(contexts["outside"].values()) == trace["call_tree"]
                    row[v]["context"] = {k: sum(c.values()) / trace["rooted"] for k, c in contexts.items()}
                    row[v]["expr_context"] = {k: c["expressions"] / max(1, trace["exclusive"]["expressions"])
                                              for k, c in contexts.items()}
                prev, now = row["before"], row["after"]
                speed = row["stock"] / now["total"]
                work = sum(now["shares"][k] for k in EVAL)
                print(cpu, name, metric, "stock %.3f  prev %.3f  evaluator10 %.3f  expr-free %.3f" %
                      (speed, prev["total"]/now["total"], speed/(1-.9*work), speed/(1-now["shares"]["Expressions"])))
                print("  ", " ".join(f"{now['shares'][k]*100:.2f}" for k in GROUPS))
                row["markers"] = inspect(f, name, metric)
    assert len(builds) == 1 and len(orders) == 2 and orders[0] == orders[1][::-1]
    return output


def render(folder):
    ranks = owners(folder)
    output = profiles(folder, ranks, "profile32", focus)
    payload = json.dumps(dict(cases=output, evaluator=EVAL, ranks=ranks), allow_nan=False).replace("<", r"\u003c")
    html = (ROOT / "hotspots/model.html").read_text()
    html = html.replace("EXPERIMENT 27", "EXPERIMENT 32").replace("experiment 26", "experiment 30")
    for prefix in ("Experiment", "Exp."):
        html = html.replace(prefix + " 26", prefix + " 30").replace(prefix + " 20", prefix + " 26")
    return html.replace("__CAPTURES__", payload) + (ROOT / "profile32/details.html").read_text()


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
