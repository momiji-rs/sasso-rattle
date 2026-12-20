"""Separate invocation counts from frame setup and explicit value clones."""
import json

from audit_source import GROUPS
from coverage_bench import BUILD, ROOT, STOCK, arguments, compare, measure, observation, run, unpack, verify
from writeidx_bench import inputs as previous

MODES = ("views", "member")
BIN = {"cold": BUILD / "reads-cold-run", **{m: BUILD / f"passargs-{m}-run" for m in MODES}}
CASES = {"bootstrap": 3, "bulma": 3, "fontawesome": 10, "large": 10, "batch": 12, "plans_compose": 8,
         "plans_each": 10, "direct_helpers": 12, "bootstrap-c": 3, "bulma-c": 3}
LONG = {"bootstrap": 12, "bulma": 12, "direct_helpers": 36}
EXTRA = {"pass_arity": "arity", "pass_members": "members", "direct_helpers": "direct"}


def save(label, data):
    (BUILD / f"passargs-{label}.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def inputs():
    return previous() | {k: ROOT / f"passargs/{v}.scss" for k, v in EXTRA.items()}


def observe(label, path, mode, reference):
    result = dict(phases={}, calls={}, frames={}, sites={})
    driver = BUILD / f"passargs-{label}-probe"
    for line in observation(driver, path, mode, reference, b"probe "):
        _, n, entry = line.decode().split(maxsplit=2)
        group, item = entry.split(".", 1)
        name, index = item.rsplit("/", 1)
        i = int(index)
        if group in ("calls", "frames"):
            assert i == 0
            result[group][name] = int(n)
        else:
            assert 0 < i <= len(GROUPS)
            phase = GROUPS[i - 1]
            if group == "phase":
                result["phases"].setdefault(phase, {})[name] = int(n)
            else:
                assert phase in ("mixins", "functions")
                result["sites"].setdefault(phase, {}).setdefault(name, {})[group] = int(n)
    meter = BUILD / ("callcost-reads-meter" if label == "cold" else f"passargs-{label}-meter")
    line, = observation(meter, path, mode, reference, b"TRAFFIC ")
    record = unpack(line)
    return dict(**result, total=record["total"], entries=record["calls"],
                traffic={k: record["by_phase"][k] for k in ("mixins", "functions", "bindings")})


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
            if name not in CASES and name not in EXTRA and name != "plans_guard":
                continue
            records = {label: observe(label, path, mode, reference) for label in BIN}
            cases.setdefault(name, {})[style] = records
        if name in cases:
            print(name, [sum(r["phases"].get("mixins", {}).values()) for r in records.values()], flush=True)
    save("counts", dict(inputs=len(paths), cases=cases))
    print("Matched stock in both styles across", len(paths), "inputs.", flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    if args.bench:
        measure(args, inputs(), BIN, CASES, LONG, "PASSARGS", save)
    else:
        check(inputs())
