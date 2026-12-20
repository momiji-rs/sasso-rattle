"""Compare each independent feature with their combination and a caller lookup experiment."""
import json

from audit_source import GROUPS
from coverage_bench import BUILD, ROOT, STOCK, arguments, compare, measure, observation, run, unpack, verify
from passargs_bench import inputs as previous

MODES = ("joined", "resume")
BIN = {"cold": BUILD / "reads-cold-run", "index": BUILD / "writeidx-index-run",
       "views": BUILD / "passargs-views-run", **{m: BUILD / f"chains-{m}-run" for m in MODES}}
CASES = {"bootstrap": 3, "bulma": 3, "fontawesome": 10, "large": 10, "grow": 8, "plans_each": 10,
         "both": 10, "outer_calls": 10, "bootstrap-c": 3, "bulma-c": 3}
LONG = {"bootstrap": 12, "bulma": 12, "outer_calls": 30}


def save(label, data):
    (BUILD / f"chains-{label}.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def inputs():
    return previous() | {"both": ROOT / "chains/combined.scss", "outer_calls": ROOT / "chains/outer.scss"}


def observe(label, path, mode, reference):
    meter = BUILD / ("callcost-reads-meter" if label == "cold" else BIN[label].name.replace("-run", "-meter"))
    line, = observation(meter, path, mode, reference, b"TRAFFIC ")
    record = unpack(line)
    result = dict(total=record["total"], entries=record["calls"], traffic=record["by_phase"])
    if label in MODES:
        driver = BUILD / f"chains-{label}-probe"
        result.update(phases={}, counters={})
        for line in observation(driver, path, mode, reference, b"probe "):
            _, n, entry = line.decode().split(maxsplit=2)
            group, item = entry.rstrip().split(".", 1)
            name, index = item.rsplit("/", 1)
            if group == "phase":
                assert 0 < int(index) <= len(GROUPS)
                result["phases"].setdefault(GROUPS[int(index) - 1], {})[name] = int(n)
            else:
                result["counters"].setdefault(group, {}).setdefault(name, {})[index] = int(n)
    return result


def check(paths):
    verify(paths, {})
    cases = {}
    for name, path in paths.items():
        for style, suffix in (("expanded", ""), ("compressed", "-c")):
            mode = "stream" + suffix
            reference = run(STOCK, path, "compile" + suffix)
            for label, binary in BIN.items():
                css, log = run(binary, path, mode)
                compare(path, label, reference[0], css)
                compare(path, label + " stderr", reference[1], log)
            if name not in CASES:
                continue
            records = {label: observe(label, path, mode, reference) for label in BIN}
            cases.setdefault(name, {})[style] = records
        if name in cases:
            print(name, [r["total"]["bytes"] for r in records.values()], flush=True)
    save("counts", dict(inputs=len(paths), cases=cases))
    print("Matched stock in both styles across", len(paths), "inputs.", flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    if args.bench:
        measure(args, inputs(), BIN, CASES, LONG, "CHAINS", save)
    else:
        check(inputs())
