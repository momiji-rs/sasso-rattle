"""Compare small samples and delayed promotion against Loops and Pairs."""
import json

from coverage_bench import BUILD, ROOT, STOCK, arguments, compare, measure, observation, run, verify
from chroma_bench import inputs as previous

MODES = ("recent", "history", "more")
BIN = {"loops": BUILD / "units-loops-run", "pairs": BUILD / "chroma-pairs-run",
        **{m: BUILD / f"adaptive-{m}-run" for m in MODES}}
CASES = {"bootstrap": 3, "bulma": 3, "fontawesome": 10, "large": 10,
         "palette": 2, "distinct": 2, "spacing": 2, "brightness": 6, "opaque": 4,
         "bootstrap-c": 3, "bulma-c": 3}
LONG = {"bootstrap": 12, "bulma": 12, "palette": 6, "distinct": 6, "spacing": 6}


def save(label, data):
    (BUILD / f"adaptive-{label}.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def inputs():
    return previous() | {k: ROOT / f"adaptive/{k}.scss" for k in ("promotion", "brightness", "spacing", "opaque")}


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
        measure(args, inputs(), BIN, CASES, LONG, "ADAPTIVE", save)
    else:
        check(inputs())
