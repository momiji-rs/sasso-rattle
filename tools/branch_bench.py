"""Compare boolean plans, short-circuit jumps and empty string equality."""
import json

from coverage_bench import BUILD, ROOT, STOCK, arguments, compare, measure, observation, run, verify
from truth_bench import inputs as previous

MODES = ("literal", "direct", "jump", "both")
BIN = {"joined": BUILD / "chains-joined-run", "group": BUILD / "truth-group-run",
       **{m: BUILD / f"branch-{m}-run" for m in MODES}}
CASES = {"bootstrap": 3, "bulma": 3, "fontawesome": 10, "large": 10,
         "compare": 10, "empty": 10, "bootstrap-c": 3, "bulma-c": 3}
LONG = {"bootstrap": 12, "bulma": 12, "compare": 30, "empty": 30}


def save(label, data):
    (BUILD / f"branch-{label}.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def inputs():
    return previous() | {k: ROOT / f"branch/{k}.scss" for k in ("compare", "empty", "effects")}


def observe(label, path, mode, reference):
    driver = BUILD / f"branch-{label}-probe"
    result = {}
    for line in observation(driver, path, mode, reference, b"probe "):
        _, n, entry = line.decode().split()
        group, item = entry.removesuffix("/0").split(".", 1)
        result.setdefault(group, {})[item] = int(n)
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
        measure(args, inputs(), BIN, CASES, LONG, "BRANCH", save)
    else:
        check(inputs())
