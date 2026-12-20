"""Measure clone and allocation traffic independently of elapsed time."""
import json

from callcost_probe import count
from coverage_bench import BUILD, ROOT, STOCK, arguments, compare, measure, observation, run, unpack, verify
from callcost_bench import inputs as previous, observe as prior

MODES = ("detach", "index")
BIN = {"cold": BUILD / "reads-cold-run", "reuse": BUILD / "callcost-reuse-run",
       **{m: BUILD / f"writeidx-{m}-run" for m in MODES}}
CASES = {"bootstrap": 3, "bulma": 3, "fontawesome": 10, "large": 10,
         "grow128": 16, "grow": 8, "grow1024": 3, "replace_keys": 5, "alternate": 8,
         "bootstrap-c": 3, "bulma-c": 3}
LONG = {"bootstrap": 12, "bulma": 12, "grow": 24, "grow1024": 8}


def save(label, data):
    (BUILD / f"writeidx-{label}.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def inputs():
    paths = previous() | {"lookups": ROOT / "callcost/lookups.scss", "replace_keys": ROOT / "writeidx/replace.scss",
                          "alternate": ROOT / "writeidx/alternate.scss", "index_guards": ROOT / "writeidx/index_guards.scss"}
    template = paths["grow"].read_text()
    assert template.count("grow(512)") == 1
    for n in (128, 1024):
        path = BUILD / f"writeidx-grow{n}.scss"
        path.write_text(template.replace("grow(512)", f"grow({n})"))
        paths[f"grow{n}"] = path
    return paths


def observe(label, path, mode, reference):
    if label not in MODES:
        return prior(label, path, mode, reference)
    result = count(label, path, mode, reference, "writeidx")
    meter = BUILD / f"writeidx-{label}-meter"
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
            if name not in CASES and name not in ("aliases", "lookups", "index_guards"):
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
        measure(args, inputs(), BIN, CASES, LONG, "WRITEIDX", save)
    else:
        check(inputs())
