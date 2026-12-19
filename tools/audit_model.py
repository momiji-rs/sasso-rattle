"""Replay experiment 21 from captured JSON without perf or a compiler checkout."""
from argparse import ArgumentParser
import json
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "results/audit"
GROUPS = {
    "Parse and validate": ["parse", "validate"],
    "Expressions": ["expressions"],
    "Builtins": ["builtins"],
    "Functions and mixins": ["functions", "function_body", "arguments", "bindings", "mixins"],
    "Statements and modules": ["statements", "modules", "declarations"],
    "Style rules": ["rules"],
    "@extend": ["extend"],
    "Emit CSS": ["emit"],
    "Pipeline": ["pipeline"],
}
EVAL = list(GROUPS)[1:7]


def profile(p):
    keys = sum(GROUPS.values(), [])
    if sorted(keys) != sorted(p["exclusive"]) or sum(p["exclusive"].values()) != p["rooted"]:
        raise ValueError("Phase partition changed")
    return {label: sum(p["exclusive"][k] for k in keys) / p["rooted"] for label, keys in GROUPS.items()}


def summarize(t, p):
    def metric(engine, field="cycles"):
        return median(s[field] for s in t[engine]["samples"])

    ratio = metric("stock") / metric("current")
    shares = profile(p["current"])
    work = sum(shares[k] for k in EVAL)
    target = ratio / 10
    required = max(1, work / (target - (1 - work))) if target > 1 - work else None
    print(" ".join(f"{x:6.2f}" for x in (
        ratio, metric("stock", "us") / metric("current", "us"),
        metric("stock", "instructions") / metric("current", "instructions"),
        metric("stock_thin") / metric("current"), max(0, 100 * (1 - target)),
        1 / (1 - shares["Expressions"]), 1 / (1 - shares["Functions and mixins"]),
        ratio / (1 - work * 0.5), ratio / (1 - work * 0.9), ratio / (1 - work))),
        f"{required:6.2f}" if required else "     —")
    return dict(ratio=ratio, shares=shares, stock=profile(p["stock"]))


def render(source):
    data = {}
    print("CPU workload       cycles   wall  instr   thin  cut %  expr∞ calls∞  eval2 eval10  eval∞  need×")
    for path in sorted(source.glob("audit-time-*.json"), reverse=True):
        timing = json.loads(path.read_text())
        cpu = timing["cpu"]
        trace = json.loads((source / f"audit-stacks-{cpu}.json").read_text())
        if cpu != trace["cpu"] or path.name != f"audit-time-{cpu}.json":
            raise ValueError("Mismatched CPU")
        for name, t in timing["cases"].items():
            print(f"{cpu:3} {name:14}", end="")
            data.setdefault(name, {})[cpu] = summarize(t, trace["cases"][name])
    if not data:
        raise ValueError(f"No measurements in {source}")
    html = (REPORT / "model.html").read_text()
    before, rest = html.split('<script id="profiles" type="application/json">')
    _, after = rest.split("</script>", 1)
    payload = json.dumps(dict(evaluator=EVAL, cases=data), indent=2, allow_nan=False).replace("<", r"\u003c")
    return before + '<script id="profiles" type="application/json">\n' + payload + "\n</script>" + after


if __name__ == "__main__":
    args = ArgumentParser(description=__doc__)
    args.add_argument("--source", type=Path, default=ROOT / "build")
    args.add_argument("--check", action="store_true", help="compare with the published snapshot")
    opts = args.parse_args()
    output = render(opts.source)
    if opts.check:
        if output != (REPORT / "model.html").read_text():
            raise SystemExit("Published model is stale")
    else:
        (opts.source / "model.html").write_text(output)
