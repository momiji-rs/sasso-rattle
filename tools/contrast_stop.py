"""Isolate retries after unitful operands in the paired statement plan."""
import json
import os

from contrast_bench import (BUILD, ROOT, OLD, arguments, inputs, measure, probes,
                            run, timed, verify)
from storage_spec import check_all

BIN = BUILD / "contrast-stop"
CASES = ("bulma", "contrast_mixed", "contrast_miss", "contrast_recover")


def workloads():
    paths = inputs()
    path = BUILD / "contrast-recover.scss"
    pairs = ["(white, 1px)"] + ["(black, 0.5)", "(white, 0.5)"] * 15 + ["(black, 0.5)"]
    source = (ROOT / "contrast/work.scss").read_text()
    path.write_text(source.replace("$fg in COLORS", "$fg, $n in " + ", ".join(pairs))
                    .replace("INPUT", "$n").replace("BATCHES", "32").replace("LIMIT", "1"))
    paths["contrast_recover"] = path
    return paths


def check(paths):
    verify({"contrast_recover": paths["contrast_recover"]}, {})
    rows = {}
    for name, path in paths.items():
        for suffix, style in (("", "expanded"), ("-c", "compressed")):
            css, log = run(OLD, path, "bounded" + suffix)
            for mode in ("pair", "stop"):
                assert run(BIN, path, mode + suffix) == (css, log)
                if name in CASES:
                    row = rows.setdefault(name, {}).setdefault(style, {})
                    row[mode] = probes(path, BUILD / "contrast-stop-profile", mode + suffix, css)
    result = dict(inputs=len(paths), cases=rows)
    (BUILD / "contrast-stop-counts.json").write_text(json.dumps(result, indent=2) + "\n")
    print("Verified", len(paths), "inputs in both styles")
    check_all({"base": (BUILD / "pathmemo-timed", "bounded"),
               **{mode: (BUILD / "contrast-stop-timed", mode) for mode in ("pair", "stop")}},
              "contrast-stop")


def cases():
    for name in CASES:
        yield "retry", name, (BIN, "pair"), (BIN, "stop")
        if name in ("contrast_miss", "contrast_recover"):
            yield "previous", name, (OLD, "bounded"), (BIN, "stop")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = workloads()
    if args.bench:
        reverse = os.getenv("CONTRAST_CONFIRM") == "1"
        comparisons = list(cases())
        if reverse:
            comparisons.reverse()
        suffix = "-confirm" if reverse else ""
        measure(args, paths, comparisons, "contrast-stop" + suffix + ".json", timed)
    else:
        check(paths)
