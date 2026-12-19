"""Check exact invalidation sets before timing alternating edits in a persistent session."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import tempfile

from edit_bench import BUILD, MODULES, PROJECTS, REFERENCE, ROOT, arguments, compare, measure, output, run
from edit_files import CHANGES

WORK = BUILD / "rule-inputs"
BIN = BUILD / "rules-fast"
APP = (ROOT / "rules/app.scss").read_text()
COUNT = 10_000


@contextmanager
def watch(path, suffix, binary=BIN):
    with sp.Popen([binary, "watch" + suffix, path, "0"], stdin=sp.PIPE, stdout=sp.PIPE) as p:
        def update(source, expected):
            p.stdin.write(os.fsencode(source) + b"\n")
            p.stdin.flush()
            modules, rules, fallback, length = map(int, p.stdout.readline().split())
            css = p.stdout.read(length)
            actual = modules, rules, fallback
            if actual != expected or len(css) != length:
                raise SystemExit(f"{source} {suffix}: expected {expected}, got {actual}, {len(css)} bytes")
            return css
        try:
            yield update, p.pid
        finally:
            p.stdin.close()
            if p.wait(timeout=10):
                raise SystemExit("Watch process failed")


def inputs():
    WORK.mkdir(exist_ok=True)
    package, version, file = PROJECTS["bulma"]
    root = MODULES / package
    if json.loads((root / "package.json").read_text())["version"] != version:
        raise SystemExit(f"Expected {package}@{version}")
    head = f'@use "{os.path.relpath(root / file, WORK)}" as vendor;\n'
    defs = APP.partition(".a {")[0].replace("$base:", "$accent: 3px;\n$base:")
    defs = defs.replace("$ink: vendor.$blue;", "$blue: vendor.$blue;\n$red: vendor.$red;")
    defs = defs.replace("$accent:", "$ink: $blue;\n$accent:")
    rows = []
    for i in range(COUNT):
        fn = "pad" if i < 1000 else "step"
        extra = " margin: $accent; color: $ink;" if i < 100 else ""
        rows.append(f".c{i} {{ width: {fn}({i % 12 + 1});{extra} }}\n")
    before = head + defs + "".join(rows)
    files = {}
    for name, old, new, n, reload in [
        ("one", ".c8473 { width:", ".c8473 { height:", 1, 0),
        ("variable", "$accent: 3px", "$accent: 5px", 100, 0),
        ("function", "step($n) + 1px", "step($n) + 4px", 1000, 0),
        ("global", "$base: 2px", "$base: 3px", COUNT, 0),
        ("palette", "$ink: $blue", "$ink: $red", 100, 0),
        ("binding", "vendor.$blue", "vendor.$red", 100, 1),
    ]:
        assert before.count(old) == 1
        path = WORK / (name + ".scss")
        path.write_text(before)
        edited = Path(str(path) + ".edit")
        edited.write_text(before.replace(old, new))
        Path(str(edited) + ".edit").write_text(before)  # Reverse pair for the full-mode check.
        files[name] = path, edited, (reload, n, 0)
    return files


def verify(files):
    first = next(iter(files.values()))[0]
    paths = [first] + [edited for _, edited, _ in files.values()]
    dart = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", *paths]))
    checks = {}
    for j, suffix in enumerate(("", "-c")):
        base = run(REFERENCE, first, "compile" + suffix)[0]
        compare(first, "Dart Sass", dart[0][j].encode(), base)
        compare(first, "hybrid", base, output(BIN, "full" + suffix, first))
        colors = []
        with watch(first, suffix) as (update, _):
            compare(first, "fill", base, update(first, (1, COUNT, 0)))
            for i, (name, (path, edited, expected)) in enumerate(files.items(), 1):
                assert path.read_bytes() == first.read_bytes()
                css = run(REFERENCE, edited, "compile" + suffix)[0]
                compare(edited, "Dart Sass", dart[i][j].encode(), css)
                if name in ("palette", "binding"):
                    colors.append(css)
                if css == base:
                    raise SystemExit(f"Unobservable change on {name}")
                compare(edited, "hybrid", css, output(BIN, "full" + suffix, edited))
                compare(edited, "session", css, update(edited, expected))
                compare(path, "revert", base, update(path, expected))
                checks[name] = dict(library_rebuilds=expected[0], rules=expected[1], css_bytes=len(css))
        compare(first, "two ways to change the same color", *colors)
        print(f"Verified {COUNT} rules, all edits and reverts, style {suffix or 'expanded'}", flush=True)
        (BUILD / f"rules-checks{suffix}.json").write_text(json.dumps(checks, indent=2) + "\n")


def guards(root, suffix, binary=BIN, rebind=False):
    entry = root / "app.scss"
    library = root / "_theme.scss"
    library.write_text("$blue: red; @function powerNumber($n,$x) { @return $n * $x; } .lib { width: 4px; }")
    base = '@use "theme" as vendor;\n' + APP
    rewired = base.replace("step($n) + 1px", "$n * 4px")
    with watch(entry, suffix, binary) as (update, _):
        def step(source, expected):
            entry.write_text(source)
            compare(entry, "guard", run(REFERENCE, entry, "compile" + suffix)[0], update(entry, expected))

        step(base, (1, 4, 0))
        step(base, (0, 0, 0))
        step(rewired, (0, 1, 0))
        step(rewired.replace("$base: 2px", "$base: 8px"), (0, 1, 0))
        step(base, (0, 2, 0))
        step(base + ".e { opacity: 0.7; }\n", (0, 1, 0))
        step(base, (0, 0, 0))
        step(base.replace("$gap", "$space"), (0, 4, 0))
        step(base, (0, 4, 0))
        for rule in [".a { @extend .lib; }", ".a { color: vendor.$blue; }",
                     ".a { .b { padding: $base; } }", '.a { content: "月"; }',
                     ".a { color: null; }", ".a { margin: 1px; } .b { color: red; }"]:
            step(base + rule, (0, 0, 1))
            step(base, (1, 4, 0))
        # Exercise bit 127, overflow fallback and a function parameter that
        # shadows an application variable.
        header = '@use "theme" as vendor;\n'
        defs = "".join(f"$x{i}: {i}px;\n" for i in range(128))
        step(header + defs + ".a { width: $x127; }", (int(not rebind), 1, 0))
        step(header + defs.replace("127px", "200px") + ".a { width: $x127; }", (0, 1, 0))
        step(header + defs + "$overflow: 1;\n.a { width: $x127; }", (0, 0, 1))
        shadow = header + "$n: 1px;\n@function f($n) { @return $n; }\n.a { width: f(2px); }"
        step(shadow, (1, 1, 0))
        step(shadow.replace("1px", "4px"), (0, 0, 0))

        # Preserve spelling, quotation and units when detaching Sass values.
        sample = header + "$v: vendor.$item;\n.a { x: $v; }\n.b { width: 2px; }"
        for i, value in enumerate(("1px", "1em", "true", "false", '"label"', "label",
                                   "#abcdef", "#ABCDEF", "oklch(50% 0.1 100)")):
            library.write_text(f"$item: {value};")
            step(sample, (1, 2 if i == 0 else 1, 0))
            step(sample.replace("2px", "3px"), (0, 1, 0))
            step(sample, (0, 1, 0))
        library.write_text("$item: 1px 2px;")
        step(sample, (0, 0, 1))
        for expr in ('@use "sass:math"; .r { x: math.random(); }',
                     '@use "sass:string"; .r { x: string.unique-id(); }'):
            library.write_text(expr)
            entry.write_text('@use "theme" as vendor;\n.a { color: red; }')
            for _ in range(2):
                update(entry, (0, 0, 1))


def transitive(root, suffix, binary=BIN):
    vendor = root / "vendor"
    shutil.copytree(MODULES / "bulma/sass", vendor)
    entry = root / "app.scss"
    entry.write_text('@use "vendor" as vendor;\n' + APP)
    target, old, new = CHANGES["bulma"]
    colors = vendor / target
    functions = vendor / "utilities/functions.scss"
    with watch(entry, suffix, binary) as (update, _):
        def step(n, rebuild=1):
            css = update(entry, (rebuild, n, 0))
            compare(entry, "transitive", run(REFERENCE, entry, "compile" + suffix)[0], css)
            return css

        base = step(4)
        assert step(0, 0) == base
        for path, before, after, count in [
            (colors, old, new, 2),
            (functions, "$value: $value * $number;", "$value: $value * $number + 1;", 2),
            (colors, old, old + "; $unused: 42px", 0),
        ]:
            source = path.read_text()
            assert source.count(before) == 1
            stat = path.stat()
            path.write_text(source.replace(before, after))
            os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
            changed = step(count)
            assert (changed != base) == bool(count)
            assert step(0, 0) == changed
            path.write_text(source)
            assert step(count) == base


def invalidation(binary=BIN, rebind=False):
    for suffix in ("", "-c"):
        with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
            guards(Path(tmp), suffix, binary, rebind)
            transitive(Path(tmp), suffix, binary)
    print("Verified rewiring, bypasses and Bulma partial changes in both styles.", flush=True)


def cases():
    for name in ("one", "variable", "function", "global", "palette", "binding"):
        yield "edit", name, (BIN, "full"), (BIN, "reload" if name == "binding" else "warm")
    yield "fill", "variable", (BIN, "full"), (BIN, "cold")
    yield "discard", "variable", (BIN, "tail"), (BIN, "warm")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run Python with assertions enabled")
    args = arguments()
    files = inputs()
    invalidation()
    verify(files)
    if args.bench:
        result = "rules-confirm.json" if os.getenv("RULE_CONFIRM") == "1" else "rules.json"
        measure(args, {k: v[0] for k, v in files.items()}, cases(), result)
