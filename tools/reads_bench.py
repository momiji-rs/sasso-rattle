"""Check variable read and expression counters outside the timed drivers."""
import json
from coverage_bench import (BUILD, ROOT, STOCK, arguments, compare, inputs as previous,
                            measure, observation, run, verify)

MODES = ("project", "cold", "text")
BIN = {"names": BUILD / "coverage-names-run", **{m: BUILD / f"reads-{m}-run" for m in MODES}}
CASES = {"bootstrap": 3, "bulma": 3, "fontawesome": 10, "large": 10, "outer_write": 30,
         "splice_raw": 15, "splice_join": 15, "expressions": 8, "bootstrap-c": 3, "bulma-c": 3}
LONG = {"bootstrap": 12, "bulma": 12}


def save(label, data):
    (BUILD / f"reads-{label}.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def inputs():
    return previous() | {"read_bindings": ROOT / "reads/bindings.scss"}


def observe(label, path, mode, reference):
    source = "coverage-names" if label == "names" else label
    driver = BUILD / f"reads-{source}-probe"
    lines = observation(driver, path, mode, reference, b"probe ")
    result = {}
    for line in lines:
        _, n, entry = line.decode().split()
        group, key = entry.removesuffix("/0").split(".", 1)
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
            if name not in CASES and name not in ("read_bindings", "splice_values", "splice_nested"):
                continue
            records = {label: observe(label, path, mode, reference) for label in BIN}
            cases.setdefault(name, {})[style] = records
        if name in cases:
            print(name, [sum(r.get("clone", {}).values()) for r in records.values()], flush=True)
    save("counts", dict(inputs=len(paths), cases=cases))
    print("Matched stock in both styles across", len(paths), "inputs.", flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    if args.bench:
        measure(args, inputs(), BIN, CASES, LONG, "READS", save)
    else:
        check(inputs())
