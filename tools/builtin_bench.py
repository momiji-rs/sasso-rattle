"""Measure specialized calls and reuse within a single full Sass compilation."""
import hashlib
import json
import os
import subprocess as sp

from eval_bench import FILES
from frameworks import MODULES, PROJECTS, STOCK, timed
from runtime import BUILD, ROOT, arguments, compare, measure

ENGINES = {k: BUILD / ("builtin-" + k) for k in ("direct", "memo", "both", "hybrid")}


def inputs():
    paths = {}
    for name, (pkg, version, entry) in PROJECTS.items():
        base = MODULES / pkg
        if json.loads((base / "package.json").read_text())["version"] != version:
            raise SystemExit(f"Expected {pkg}@{version}")
        paths[name] = base / entry
    if len(FILES) != 11:
        raise SystemExit("Expected the eleven evaluator cases")
    paths.update({p.stem: p for p in FILES})
    palette = ROOT / "builtins/palette.scss"
    unique = BUILD / "palette-unique.scss"
    unique.write_text(palette.read_text().replace("$i % 16", "$i % 1024"))
    paths.update(repeat=palette, unique=unique, guards=ROOT / "builtins/guards.scss",
                 series=ROOT / "vm/series.scss", loop_guards=ROOT / "vm/guards.scss")
    return paths


def run(binary, path, mode):
    p = sp.run([binary, mode, path, "0"], capture_output=True, check=True)
    size, css = p.stdout.split(b"\n", 1)
    if len(css) != int(size):
        raise SystemExit(f"Bad record on {path}")
    return css, p.stderr


def counts(path, reference):
    rows = {}
    for engine, binary in {"stock": BUILD / "calls", **{
            k: exe.with_name(exe.name + "-counts") for k, exe in ENGINES.items()}}.items():
        css, stderr = run(binary, path, "compile")
        compare(path, engine + " counters", reference, css)
        row = {}
        for line in stderr.decode().splitlines():
            if line.startswith("probe "):
                _, n, key = line.split(maxsplit=2)
                row[key] = int(n)
        rows[engine] = row
    return rows


def check(paths):
    dart = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", *paths.values()]))
    banner = json.loads((ROOT / "results/runtime/framework-css.json").read_text())["bootstrap"]["compile-c"]
    stats = {}
    for (name, path), styles in zip(paths.items(), dart, strict=True):
        for mode, source in zip(("compile", "compile-c"), styles, strict=True):
            stock, stderr = run(STOCK, path, mode)
            if (name, mode) == ("bootstrap", "compile-c"):
                if any(hashlib.sha256(data).hexdigest() != banner[key]
                       for key, data in (("sasso", stock), ("dart_sass", source.encode()))):
                    raise SystemExit("Unexpected Bootstrap banner or body")
            else:
                compare(path, "Dart Sass", source.encode(), stock)
            for engine, binary in ENGINES.items():
                css, diagnostics = run(binary, path, mode)
                compare(path, engine, stock, css)
                compare(path, engine + " diagnostics", stderr, diagnostics)
            if mode == "compile":
                stats[name] = counts(path, stock)
        print(f"Checked {name} in both styles.", flush=True)
    for engine in ("memo", "both", "hybrid"):
        hits = {k: v for k, v in stats["guards"][engine].items() if k.startswith("hit.")}
        if hits != {"hit.extract/1": 1, "hit.opacity-value/1": 1, "hit.score/1": 1}:
            raise SystemExit(f"{engine} guard failure {hits}")
        if (stats["repeat"][engine].get("hit.weighted/1") != 1008
                or stats["unique"][engine].get("hit.weighted/1", 0)):
            raise SystemExit(f"{engine} unexpected palette reuse")
    (BUILD / "builtin-counts.json").write_text(json.dumps(stats, indent=2) + "\n")


def cases(confirm):
    names = ["bulma", "bootstrap", "fontawesome", "repeat", "unique"]
    if not confirm:
        names.extend(["module_calls", "user_functions", "large", "series"])
    for name in names:
        for engine in reversed(ENGINES) if confirm else ENGINES:
            yield engine, name, (STOCK, "compile"), (ENGINES[engine], "compile")


if __name__ == "__main__":
    args = arguments()
    paths = inputs()
    check(paths)
    if args.bench:
        confirm = os.getenv("CALL_CONFIRM") == "1"
        measure(args, paths, cases(confirm), "builtin-confirm.json" if confirm else "builtin.json", timed)
