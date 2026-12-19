"""Compare slots, an expression VM and numeric loop bytecode on full compilations."""
import hashlib
import json
import os
import subprocess as sp

from eval_bench import FILES
from frameworks import MODULES, PROJECTS, STOCK, timed
from runtime import BUILD, ROOT, arguments, compare, measure, output

ENGINES = {name: BUILD / ("vm-" + name) for name in ("slots", "tape", "registers", "combined")}
FIELDS = ("reads", "hint_hits", "local_scans", "ast_calls", "program_runs", "opcodes")


def cases(paths, confirm):
    engines = ("combined", "registers", "slots") if confirm else ("slots", "tape", "registers")
    for name in paths:
        if name == "guards" or (confirm and name not in PROJECTS and name != "series"):
            continue
        for engine in engines:
            yield engine, name, (STOCK, "compile"), (ENGINES[engine], "compile")


def counters(binary, path, expected, keys):
    run = sp.run([BUILD / binary, "compile", path, "0"], capture_output=True, check=True)
    compare(path, binary, expected, run.stdout.split(b"\n", 1)[1])
    label, counts = run.stderr.splitlines()[-1].split(maxsplit=1)
    assert label == b"counts"
    return dict(zip(keys, json.loads(counts)[:len(keys)], strict=True))


def check():
    paths = {}
    for name, (pkg, version, entry) in PROJECTS.items():
        root = MODULES / pkg
        if json.loads((root / "package.json").read_text())["version"] != version:
            raise SystemExit(f"Expected {pkg}@{version}")
        paths[name] = root / entry
    if len(FILES) != 11:
        raise SystemExit("Expected 11 evaluator inputs")
    paths.update({p.stem: p for p in FILES})
    paths["series"] = ROOT / "vm/series.scss"
    paths["guards"] = ROOT / "vm/guards.scss"
    dart = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", *paths.values()]))
    banner = json.loads((ROOT / "results/runtime/framework-css.json").read_text())["bootstrap"]["compile-c"]
    stats = {}
    for (name, path), styles in zip(paths.items(), dart, strict=True):
        for mode, source in zip(("compile", "compile-c"), styles, strict=True):
            stock = output(STOCK, mode, path)
            if (name, mode) == ("bootstrap", "compile-c"):
                if any(hashlib.sha256(data).hexdigest() != banner[key]
                       for key, data in (("sasso", stock), ("dart_sass", source.encode()))):
                    raise SystemExit("Unexpected Bootstrap banner or body")
            else:
                compare(path, "Dart Sass", source.encode(), stock)
            for engine, binary in ENGINES.items():
                compare(path, engine, stock, output(binary, mode, path))
        expected = output(STOCK, "compile", path)
        row = counters("vm-counts", path, expected, FIELDS)
        regs = counters("registers-counts", path, expected, ("attempts", "lowered", "completed", "steps"))
        row["loops"] = regs
        row["total_nodes"] = row["ast_calls"] + row["opcodes"] - row["program_runs"]
        stats[name] = row
        print(f"{name:22} {row['hint_hits']:7}/{row['reads']:7} reads, "
              f"{row['opcodes']:7}/{row['total_nodes']:7} expression nodes, "
              f"{regs['completed']:5}/{regs['attempts']:5} loops", flush=True)
    for key in ("hint_hits", "local_scans", "program_runs"):
        if not stats["guards"][key]:
            raise SystemExit(f"Guard fixture did not exercise {key}")
    guard = stats["guards"]["loops"]
    if not 0 < guard["completed"] < guard["lowered"] < guard["attempts"]:
        raise SystemExit("Expected both static and fuel bailouts")
    if stats["series"]["loops"]["completed"] != 10:
        raise SystemExit("Expected ten completed outer loops")
    (BUILD / "vm-coverage.json").write_text(json.dumps(stats, indent=2) + "\n")
    return paths


if __name__ == "__main__":
    args = arguments()
    files = check()
    if args.bench:
        confirm = os.getenv("VM_CONFIRM") == "1"
        measure(args, files, cases(files, confirm), "vm-confirm.json" if confirm else "vm.json", timed)
