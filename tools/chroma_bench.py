"""Compare color cache hits, invalidations and warm end-to-end timings."""
import json

from coverage_bench import BUILD, ROOT, STOCK, arguments, compare, measure, observation, run, verify
from units_bench import inputs as previous

MODES = ("fixed", "single", "pairs")
BIN = {"loops": BUILD / "units-loops-run", **{m: BUILD / f"chroma-{m}-run" for m in MODES}}
CASES = {"bootstrap": 3, "bulma": 3, "fontawesome": 10, "large": 10,
         "palette": 2, "distinct": 2, "rebind_color": 24,
         "bootstrap-c": 3, "bulma-c": 3}
LONG = {"bootstrap": 12, "bulma": 12, "palette": 6, "distinct": 6}


def save(label, data):
    (BUILD / f"chroma-{label}.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def inputs():
    return previous() | {k: ROOT / f"chroma/{k}.scss" for k in ("palette", "distinct", "rebind_color", "color_effects")}


def observe(label, path, mode, reference):
    driver = BUILD / BIN[label].name.replace("-run", "-probe")
    result = {}
    for line in observation(driver, path, mode, reference, b"probe "):
        _, n, entry = line.decode().split()
        group, item = entry.split(".", 1)
        key, index = item.rsplit("/", 1)
        if label == "loops" and group != "calls":
            continue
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
        measure(args, inputs(), BIN, CASES, LONG, "CHROMA", save)
    else:
        check(inputs())
