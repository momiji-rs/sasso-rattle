"""Time three independent Rust prototypes against the original ScopedAlloc path."""
import hashlib
import json
import os
from pathlib import Path
from statistics import median
import subprocess as sp

from eval_bench import ARENA, FILES, compare, output
from prepare import BUILD, PIN, ROOT
from run import arguments, invoke
from runtime_cases import inputs, ROOT as INPUT_DIR

INDEX = BUILD / "index-rust"
FOLD = BUILD / "fold-rust"
BATCH = BUILD / "components"
RECIPES = ("large", "palette_1", "palette_4", "palette_64", "palette_400", "badges")


def check():
    paths = {p.stem: p for p in FILES}
    paths.update(inputs())
    for name in RECIPES:
        edited = INPUT_DIR / (name + "-edit.scss")
        edited.write_text(paths[name].read_text().replace('("', '("edited-', 1))
        paths[name + "-edit"] = edited
    saved = json.loads((ROOT / "results/runtime/dart-sass-1.104.1.json").read_text())
    if set(saved) != {p.name for p in paths.values()}:
        raise SystemExit("Unexpected runtime input inventory")
    live = os.getenv("DART_PARITY") == "1"
    if live:
        dart = json.loads(sp.check_output(["node", ROOT / "tools/eval_oracle.cjs", *paths.values()]))
    for j, suffix in enumerate(("", "-c")):
        reference = {}
        for i, (name, path) in enumerate(paths.items()):
            css = output(ARENA, "compile" + suffix, path)
            if hashlib.sha256(css).hexdigest() != saved[path.name][j]:
                raise SystemExit(f"Unexpected Rust CSS on {name} {suffix}")
            if live:
                compare(path, "Dart Sass", dart[i][j].encode(), css)
            for binary in (INDEX, FOLD):
                compare(path, binary.name, css, output(binary, "compile" + suffix, path))
            reference[name] = css
        for name in RECIPES:
            path = paths[name]
            for mode in ("stock", "fresh", "stock-edit", "edit"):
                css = reference[name]
                if mode.endswith("edit"):
                    css += reference[name + "-edit"]
                compare(path, mode, css, output(BATCH, mode + suffix, path))
    print(f"Matched {len(paths)} inputs in both styles on both engines and {len(RECIPES)} recipes."
          + (" Verified live against Dart Sass 1.104.1." if live else ""), flush=True)
    return paths


def cases():
    for variant, engine, names in [
        ("index", INDEX, ["get_32", "get_64", "get_512", "get_2048", "get_8192",
                          "icon_reads", "icon_equality", "mutate_512", "large_map_literal",
                          "each_map", "large", "user_functions"]),
        ("fold", FOLD, ["scope_5", "scope", "scope_128", "scope_512", "triangular",
                        "overflow", "arithmetic", "large", "user_functions"]),
    ]:
        for name in names:
            yield variant, name, (ARENA, "compile"), (engine, "compile")
    for name in RECIPES:
        yield "fresh", name, (BATCH, "stock"), (BATCH, "fresh")
    yield "edit", "large", (BATCH, "stock-edit"), (BATCH, "edit")


def instructions(command, path, count, expected):
    # Subtract out startup, correctness checks and warm-up. The two processes
    # use the same binary, file, mode and output. perf measures user mode.
    dest = BUILD / "runtime-perf.csv"
    def read(n):
        run = sp.run(["perf", "stat", "-o", dest, "-x,", "-e", "instructions:u",
                      "--", *command, path, str(n)], capture_output=True, check=True)
        compare(path, "perf", expected, run.stdout)
        return int(next(line.split(",")[0] for line in dest.read_text().splitlines()
                        if ",instructions:u," in line))
    delta = read(count + 1) - read(1)
    if delta <= 0:
        raise SystemExit("Bad perf count")
    return delta / count


def measure(args, paths, workloads, filename, timer=invoke):
    os.sched_setaffinity(0, {args.cpu})
    host = next(line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                if line.startswith("model name"))
    rows = []
    for variant, name, first, second in workloads:
        path = paths[name]
        commands = (first, second)
        expected = output(*first, path)
        counts = []
        for command in commands:
            css, elapsed = timer(*command, path, 2)
            compare(path, "calibration", expected, css)
            counts.append(max(1, min(4096, round(30_000_000 / elapsed))))
        samples = [[], []]
        for i in [0, 1, 1, 0] * args.rounds:
            css, elapsed = timer(*commands[i], path, counts[i])
            compare(path, "timing", expected, css)
            if elapsed <= 0:
                raise SystemExit("Bad timer")
            samples[i].append(elapsed / 1000)
        a, b = map(median, samples)
        row = dict(variant=variant, case=name, iterations=counts, stock_us=samples[0],
                   candidate_us=samples[1], speedup=a / b)
        if os.getenv("RUNTIME_PERF") == "1":
            row["instructions"] = [instructions(c, path, n, expected)
                                   for c, n in zip(commands, counts)]
        rows.append(row)
        print(f"{variant:6} {name:20} {a:10.2f} -> {b:10.2f} us  {a/b:7.2f}x", flush=True)
    result = dict(sasso=PIN, cpu=args.cpu, model=host, rounds=args.rounds,
                  rustc=sp.check_output([os.getenv("RUSTC", "rustc"), "-V"], text=True).strip(),
                  measurements=rows)
    (BUILD / filename).write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    args = arguments()
    paths = check()
    if args.bench:
        measure(args, paths, cases(), "runtime.json")
