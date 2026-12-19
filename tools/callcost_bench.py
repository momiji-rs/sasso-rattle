"""Measure clone and allocation traffic independently of elapsed time."""
import json

from callcost_probe import count
from coverage_bench import BUILD, ROOT, STOCK, arguments, compare, measure, observation, run, unpack, verify
from reads_bench import inputs as previous

MODES = ("move", "reuse")
BIN = {"cold": BUILD / "reads-cold-run", **{m: BUILD / f"callcost-{m}-run" for m in MODES}}
CASES = {"bootstrap": 3, "bulma": 3, "fontawesome": 10, "large": 10, "grow": 8,
         "bootstrap-c": 3, "bulma-c": 3}
LONG = {"bootstrap": 12, "bulma": 12}


def save(label, data):
    (BUILD / f"callcost-{label}.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def inputs():
    return previous() | {k: ROOT / f"callcost/{k}.scss" for k in ("grow", "aliases")}


def observe(label, path, mode, reference):
    source = "reads" if label == "cold" else label
    result = count(source, path, mode, reference)
    meter = BUILD / f"callcost-{source}-meter"
    line, = observation(meter, path, mode, reference, b"TRAFFIC ")
    record = unpack(line)
    return dict(**result, total=record["total"], builtins=record["by_phase"]["builtins"])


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
            if name not in CASES and name != "aliases":
                continue
            records = {label: observe(label, path, mode, reference) for label in BIN}
            cases.setdefault(name, {})[style] = records
        if name in cases:
            print(name, [sum(r["phases"].get("builtins", {}).values()) for r in records.values()], flush=True)
    save("counts", dict(inputs=len(paths), cases=cases))
    print("Matched stock in both styles across", len(paths), "inputs.", flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    if args.bench:
        measure(args, inputs(), BIN, CASES, LONG, "CALLCOST", save)
    else:
        check(inputs())
