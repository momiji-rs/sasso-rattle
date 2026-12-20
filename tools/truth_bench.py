"""Compare condition-only evaluation with selective cloning of the left operand."""
import json

from audit_source import GROUPS
from coverage_bench import BUILD, ROOT, STOCK, arguments, compare, measure, observation, run, unpack, verify
from chains_bench import inputs as previous

MODES = ("predicate", "group", "select")
BIN = {"joined": BUILD / "chains-joined-run", **{m: BUILD / f"truth-{m}-run" for m in MODES}}
CASES = {"bootstrap": 3, "bulma": 3, "fontawesome": 10, "large": 10, "conditions": 10, "selection": 10,
         "logic": 24, "bootstrap-c": 3, "bulma-c": 3}
LONG = {"bootstrap": 12, "bulma": 12, "conditions": 30, "selection": 30}


def save(label, data):
    (BUILD / f"truth-{label}.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def inputs():
    return previous() | {k: ROOT / f"truth/{k}.scss" for k in ("conditions", "selection", "logic")}


def observe(label, path, mode, reference):
    meter = BUILD / BIN[label].name.replace("-run", "-meter")
    line, = observation(meter, path, mode, reference, b"TRAFFIC ")
    record = unpack(line)
    result = dict(total=record["total"], entries=record["calls"], traffic=record["by_phase"])
    driver = BUILD / f"truth-{label}-probe"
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
        measure(args, inputs(), BIN, CASES, LONG, "TRUTH", save)
    else:
        check(inputs())
