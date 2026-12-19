"""Differential tests and timings for actual alternating edits to SCSS applications."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess as sp
import tempfile

from builtin_bench import run
from frameworks import MODULES, PROJECTS, STOCK as REFERENCE
from runtime import BUILD, ROOT, arguments, compare, measure, output

WORK = BUILD / "edits"
STOCK, HYBRID, SCALAR = [BUILD / ("edit-" + name) for name in ("stock", "hybrid", "scalar")]


def inputs():
    WORK.mkdir(exist_ok=True)
    paths = {}
    app = (ROOT / "incremental/app.scss").read_text()
    for name, (package, version, file) in PROJECTS.items():
        root = MODULES / package
        if json.loads((root / "package.json").read_text())["version"] != version:
            raise SystemExit(f"Expected {package}@{version}")
        header = f'@use "{os.path.relpath(root / file, WORK)}" as vendor;\n'
        paths[name] = (header + app, header + app.replace("4px", "7px").replace("#334455", "#789abc"))
    text = (ROOT / "incremental/scalars.scss").read_text()
    for name, n in (("repeat", 16), ("unique", 1024)):
        before = text.replace("$i % 16", f"$i % {n}")
        paths[name] = (before, before.replace(", 24,", ", 25,"))
    for name, filename, old, new in (
        ("guards", "incremental/guards.scss", "$gain: 20", "$gain: 21"),
        ("colors", "builtins/guards.scss", "$offset: 22", "$offset: 23"),
        ("loops", "vm/series.scss", "128,", "129,"),
    ):
        before = (ROOT / filename).read_text()
        paths[name] = before, before.replace(old, new)
    files = {}
    for name, (before, after) in paths.items():
        assert before != after
        p = WORK / (name + ".scss")
        p.write_text(before)
        Path(str(p) + ".edit").write_text(after)
        files[name] = p
    return files


@contextmanager
def watch(binary, path, suffix):
    with sp.Popen([binary, "watch" + suffix, path, "0"], stdin=sp.PIPE, stdout=sp.PIPE) as p:
        def update(source, expected_hit):
            p.stdin.write(os.fsencode(source) + b"\n")
            p.stdin.flush()
            hit, length = map(int, p.stdout.readline().split())
            css = p.stdout.read(length)
            if hit != expected_hit or len(css) != length:
                raise SystemExit(f"Unexpected hit {hit} on {source}, expected {expected_hit}")
            return css
        try:
            yield update
        finally:
            p.stdin.close()
            if p.wait(timeout=10):
                raise SystemExit("Watch process failed")


def verify_edits(paths):
    files = [p for path in paths.values() for p in (path, Path(str(path) + ".edit"))]
    dart = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", *files]))
    stats = {}
    for i, (name, path) in enumerate(paths.items()):
        for j, suffix in enumerate(("", "-c")):
            pair = []
            for k in (0, 1):
                src = files[i * 2 + k]
                css, _ = run(REFERENCE, src, "compile" + suffix)
                oracle = dart[i * 2 + k][j].encode()
                if name == "bootstrap" and suffix == "-c":
                    banner, sep, body = oracle.partition(b"*/")
                    assert sep and banner.count(b"\n") == 4
                    oracle = banner.replace(b"\n", b"\n  ") + sep + body
                compare(src, "Dart Sass", oracle, css)
                pair.append(css)
            if pair[0] == pair[1]:
                raise SystemExit(f"Edit is not observable on {name}")
            for binary in (STOCK, HYBRID, SCALAR):
                compare(path, binary.name, pair[0], output(binary, "full" + suffix, path))
                with watch(binary, path, suffix) as update:
                    for n in range(3):
                        src = files[i * 2 + n % 2]
                        css = update(src, n > 0 and name in PROJECTS)
                        compare(src, binary.name + " session", pair[n % 2], css)
        p = sp.run([BUILD / "edit-counts", "full", path, "0"], capture_output=True, check=True)
        compare(path, "probe", output(STOCK, "full", path), p.stdout.split(b"\n", 1)[1])
        stats[name] = {key: int(n) for label, n, key in (s.split() for s in p.stderr.decode().splitlines())
                       if label == "probe"}
        print(f"{name}: original, edit and revert checked in both styles", flush=True)
    if stats["repeat"].get("hit.work/3") != 1008 or "hit.work/3" in stats["unique"]:
        raise SystemExit("Unexpected numeric reuse")
    if "hit.scaled/1" in stats["guards"] or stats["guards"].get("hit.sign/1") != 1:
        raise SystemExit("Unexpected scalar or captured value reuse")
    (BUILD / "edit-counts.json").write_text(json.dumps(stats, indent=2) + "\n")


def invalidation():
    with tempfile.TemporaryDirectory(dir=BUILD) as temp:
        root = Path(temp)
        entry = root / "app.scss"
        header = '@use "theme" as vendor;\n'
        app = (ROOT / "incremental/app.scss").read_text()
        (root / "palette").mkdir()
        index = root / "palette/_index.scss"
        shadow = root / "_palette.scss"
        theme = root / "_theme.scss"
        for suffix in ("", "-c"):
            for binary in (STOCK, HYBRID, SCALAR):
                index.write_text("$size: 3px;")
                shadow.unlink(missing_ok=True)
                base = '@use "palette" as p; $gap: p.$size; .lib { width: $gap; }'
                theme.write_text(base)
                with watch(binary, entry, suffix) as update:
                    def step(hit, text=header + app, dynamic=False):
                        entry.write_text(text)
                        css = update(entry, hit)
                        if not dynamic:
                            compare(entry, binary.name, run(REFERENCE, entry, "compile" + suffix)[0], css)

                    step(False)
                    step(True, header + app.replace("$size * $grid", "$size * $grid + 1px"))
                    step(True, header + app.replace("4px", "8px"))
                    # Equal length and identical timestamps still invalidate.
                    old = index.stat()
                    index.write_text("$size: 9px;")
                    os.utime(index, ns=(old.st_atime_ns, old.st_mtime_ns))
                    step(False)
                    step(True)
                    shadow.write_text("$size: 5px;")
                    step(False)
                    shadow.unlink()
                    step(False)
                    theme.write_text(base.replace("width", "height"))
                    step(False)
                    step(True)
                    step(False, header + ".app { width: vendor.$gap; }")
                    step(False, header + ".app { @extend .lib; height: 2px; }")
                    step(False, header + '.app { content: "月"; }')
                    step(False, header.replace("vendor", "*") + app)
                    step(False)
                    step(True)
                    step(False, header.replace("vendor", "pkg") + app)
                    for volatile in ('@use "sass:math"; .r {x: math.random();}',
                                     '@use "sass:string"; .r {x: string.unique-id();}'):
                        theme.write_text(volatile)
                        step(False, dynamic=True)
                        step(False, dynamic=True)
    print("Invalidation and bypass checks passed on all three binaries in both styles.", flush=True)


def cases(confirm):
    for name in PROJECTS:
        if not confirm:
            yield "scalar", name, (HYBRID, "full"), (SCALAR, "full")
            yield "fill", name, (SCALAR, "full"), (SCALAR, "cold")
        yield "edit", name, (SCALAR, "full"), (SCALAR, "warm")
        yield "stock-edit", name, (STOCK, "full"), (STOCK, "warm")
    for name in ("repeat", "unique"):
        yield "scalar", name, (HYBRID, "full"), (SCALAR, "full")


if __name__ == "__main__":
    args = arguments()
    sources = inputs()
    verify_edits(sources)
    invalidation()
    if args.bench:
        confirm = os.getenv("EDIT_CONFIRM") == "1"
        measure(args, sources, cases(confirm), "edit-confirm.json" if confirm else "edit.json")
