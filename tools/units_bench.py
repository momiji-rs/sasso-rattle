"""Compare unit-aware loop programs and two levels of result reuse."""
import json

from coverage_bench import BUILD, ROOT, STOCK, arguments, compare, measure, observation, run, verify
from branch_bench import inputs as previous

MODES = ("loops", "reuse", "both")
BIN = {"joined": BUILD / "chains-joined-run", **{m: BUILD / f"units-{m}-run" for m in MODES}}
CASES = {"bootstrap": 3, "bulma": 3, "fontawesome": 10, "large": 10,
         "decimal": 2, "repeated_kernel": 10, "scalar": 5, "bindings": 24,
         "bootstrap-c": 3, "bulma-c": 3}
LONG = {"bootstrap": 12, "bulma": 12, "decimal": 6, "repeated_kernel": 30}


def save(label, data):
    (BUILD / f"units-{label}.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def inputs():
    return previous() | {k: ROOT / f"units/{k}.scss" for k in ("decimal", "repeated_kernel", "bindings", "precision")}


def observe(label, path, mode, reference):
    driver = BUILD / f"units-{label}-probe"
    result = {}
    for line in observation(driver, path, mode, reference, b"probe "):
        _, n, entry = line.decode().split()
        group, item = entry.split(".", 1)
        key, index = item.rsplit("/", 1)
        if group == "loop":
            result.setdefault(group, {}).setdefault(key, {})[index] = int(n)
        else:
            assert index == "0"
            result.setdefault(group, {})[key] = int(n)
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
            print(name, [r["calls"]["owned"] for r in records.values()], flush=True)
    save("counts", dict(inputs=len(paths), cases=cases))
    print("Matched stock in both styles across", len(paths), "inputs.", flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    if args.bench:
        measure(args, inputs(), BIN, CASES, LONG, "UNITS", save)
    else:
        check(inputs())
