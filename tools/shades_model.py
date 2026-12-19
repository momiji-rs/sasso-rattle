"""Replay exact color equality traces under alternative capacity policies."""
from argparse import ArgumentParser
from collections import OrderedDict
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def hits(trace, limit, policy):
    entries = OrderedDict()
    count = 0
    for key in trace:
        if key in entries:
            count += 1
            if policy == "lru":
                entries.move_to_end(key)
        else:
            if len(entries) == limit:
                if policy == "clear":
                    entries.clear()
                elif policy == "fixed":
                    continue
                else:
                    entries.popitem(last=False)
            entries[key] = None
    return count


def render(folder):
    traces = json.loads((folder / "shades-trace.json").read_text())
    counters = json.loads((folder / "shades-counts.json").read_text())["cases"]
    series = {}
    for name, trace in traces.items():
        row = counters[name]["expanded"]["hsl"]
        assert len(trace) == sum(n for k, n in row.items() if k.startswith("total."))
        measured = sum(n for k, n in row.items() if k.startswith("hit."))
        curves = {p: [hits(trace, limit, p) for limit in range(1, 257)] for p in ("clear", "lru", "fixed")}
        assert curves["clear"][63] == measured
        distinct = len(set(trace))
        if distinct <= 256:
            assert all(values[-1] == len(trace) - distinct for values in curves.values())
        print(name, len(trace), distinct, "hits at 21, 32, 64, 128, 256 entries")
        for policy, values in curves.items():
            print(policy, *(values[i - 1] for i in (21, 32, 64, 128, 256)))
        series[name] = dict(total=len(trace), unique=distinct, curves=curves)
    html = (ROOT / "shades/model.html").read_text()
    return html.replace("__DATA__", json.dumps(series, separators=(",", ":")))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/shades")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    target = args.folder / "model.html"
    content = render(args.folder)
    if args.write:
        target.write_text(content)
    elif target.read_text() != content:
        raise SystemExit("Regenerate model.html with --write")
