"""Change one member or call in an existing Sass module with a validated file trace."""
import json
import os
from pathlib import Path
import subprocess as sp
import tempfile

from rule_bench import (BIN as PREVIOUS, BUILD, COUNT, MODULES, PROJECTS, REFERENCE, ROOT,
                        arguments, compare, inputs as rule_inputs, invalidation, measure, run, watch)

BIN = BUILD / "modules-fast"
WORK = BUILD / "module-inputs"


def inputs():
    WORK.mkdir(exist_ok=True)
    previous = rule_inputs()
    base = previous["binding"][0].read_text()
    paths = {}
    for name, old, new, dirty in [
        ("binding", "vendor.$blue", "vendor.$red", 100),
        ("unused", "vendor.$blue", "vendor.$green", 100),
        ("argument", "powerNumber(2, 3)", "powerNumber(3, 3)", COUNT),
        ("local", "$accent: 3px", "$accent: 5px", 100),
        ("small-call", "powerNumber(3, 2)", "powerNumber(4, 2)", 100),
        ("bootstrap", "vendor.$blue", "vendor.$orange", 100),
    ]:
        before = base
        if name == "small-call":
            before = (base.replace("$accent: 3px;\n", "")
                      .replace("$ink: $blue;", "$accent: vendor.powerNumber(3, 2);\n$ink: $blue;")
                      .replace("margin: $accent;", "margin: $accent * 1px;"))
        if name == "bootstrap":
            pkg, version, file = PROJECTS[name]
            root = MODULES / pkg
            if json.loads((root / "package.json").read_text())["version"] != version:
                raise SystemExit(f"Expected {pkg}@{version}")
            header = f'@use "{os.path.relpath(root / file, WORK)}" as vendor;\n'
            before = header + base.partition("\n")[2].replace("vendor.powerNumber(2, 3)", "8")
        assert before.count(old) == 1
        path = WORK / (name + ".scss")
        edited = Path(str(path) + ".edit")
        path.write_text(before)
        edited.write_text(before.replace(old, new))
        paths[name] = path, edited, dirty
    return paths


def verify(paths):
    # The first four cases have identical initial text. Only send distinct
    # sources to Dart Sass and stock sasso, keeping the same import base.
    distinct = {p.read_bytes(): p for pair in paths.values() for p in pair[:2]}
    dart = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", *distinct.values()]))
    records = {}
    for j, suffix in enumerate(("", "-c")):
        golden = {}
        for i, (source, path) in enumerate(distinct.items()):
            css = run(REFERENCE, path, "compile" + suffix)[0]
            oracle = dart[i][j].encode()
            if path.name.startswith("bootstrap.") and suffix:
                banner, sep, body = oracle.partition(b"*/")
                assert sep and banner.count(b"\n") == 4
                oracle = banner.replace(b"\n", b"\n  ") + sep + body
            compare(path, "Dart Sass", oracle, css)
            golden[source] = css
        for name, (path, edited, dirty) in paths.items():
            initial, changed = (golden[f.read_bytes()] for f in (path, edited))
            if initial == changed:
                raise SystemExit(f"Unobservable edit on {name}")
            row = records.setdefault(name, {"rules": dirty})
            for binary in (PREVIOUS, BIN):
                rebuild = int(binary == PREVIOUS and name != "local")
                with watch(path, suffix, binary) as (update, _):
                    compare(path, "fill", initial, update(path, (1, COUNT, 0)))
                    compare(edited, "edit", changed, update(edited, (rebuild, dirty, 0)))
                    compare(path, "revert", initial, update(path, (rebuild, dirty, 0)))
                row[binary.name + "_rebuilds"] = rebuild
            row["compressed_bytes" if suffix else "expanded_bytes"] = len(changed)
        print(f"Verified six edits and reversions on both engines in {suffix or 'expanded'}.", flush=True)
    (BUILD / "modules-checks.json").write_text(json.dumps(records, indent=2) + "\n")


def export_guards():
    # Forwarded variables may be reassigned after @forward. Functions can
    # also have a prefix at the use site and a different built-in namespace.
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        root = Path(tmp)
        entry = root / "app.scss"
        top = root / "_theme.scss"
        leaf = root / "_leaf.scss"
        original = '''@use "sass:math" as m;
$gap: 4px;
$other: 7px;
@function half($x) { @return m.div($x, 2); }
@function captured($x) { @return $x + $gap; }
@function touch($x) { $gap: $x !global; @return $gap; }
'''
        header = '@use "theme" as v;\n'
        base = header + """$size: v.$ui-other;
$factor: v.ui-half(6px);
.a { width: $size; }
.b { height: $factor; }
"""
        for suffix in ("", "-c"):
            leaf.write_text(original)
            top.write_text('@forward "leaf" as ui-*; @use "leaf"; leaf.$gap: 5px; .lib { z-index: 1; }')
            with watch(entry, suffix, BIN) as (update, _):
                def step(text, reload, rules):
                    entry.write_text(text)
                    css = update(entry, (reload, rules, 0))
                    compare(entry, "forward", run(REFERENCE, entry, "compile" + suffix)[0], css)
                    return css

                first = step(base, 1, 2)
                other = base.replace("ui-other", "ui-gap")
                assert step(other, 0, 1) != first
                assert step(other.replace("6px", "8px"), 0, 1) != first
                assert step(base, 0, 2) == first
                saved = leaf.stat()
                leaf.write_text(original.replace("7px", "9px"))
                os.utime(leaf, ns=(saved.st_atime_ns, saved.st_mtime_ns))
                # Simultaneous change to an import and the call argument.
                assert step(base.replace("6px", "8px"), 1, 2) != first
                assert step(base, 0, 1) != first
                leaf.write_text(original)
                assert step(base, 1, 1) == first
                # Calls reading globals and writing globals must never be
                # replayed as isolated definitions, even on the way back.
                captured = other.replace("ui-half", "ui-captured")
                step(captured, 1, 2)
                step(captured.replace("6px", "7px"), 1, 1)
                step(other, 1, 1)
                touched = other.replace("ui-half", "ui-touch")
                step(touched, 1, 1)
                step(touched.replace("6px", "8px"), 1, 1)
                step(other, 1, 1)
                step(base, 0, 1)
                # A different public alias with the same value needs no CSS work.
                leaf.write_text(original + "$same: $other;\n")
                assert step(base, 1, 0) == first
                assert step(base.replace("ui-other", "ui-same"), 0, 0) == first
                # Re-resolve module paths even on a hit.
                (root / "palette").mkdir(exist_ok=True)
                (root / "palette/_index.scss").write_text("$red: #123; $blue: #456;")
                palette = '@use "palette" as c;\n$x: c.$red;\n.a { color: $x; }'
                shadow = root / "_palette.scss"
                step(palette, 1, 1)
                shadow.write_text("$red: #789; $blue: #abc;")
                step(palette.replace("$red", "$blue"), 1, 1)
                shadow.unlink()
                step(palette, 1, 1)
    print("Verified forwarded origins, captured globals, writes and shadowing.", flush=True)


def cases(paths):
    for name in paths:
        mode = "warm" if name == "local" else "reload"
        yield "session", name, (PREVIOUS, mode), (BIN, "warm")
    for name in ("binding", "bootstrap"):
        yield "fill", name, (PREVIOUS, "cold"), (BIN, "cold")
    for name in ("binding", "argument"):
        yield "full", name, (BIN, "full"), (BIN, "warm")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run Python with assertions enabled")
    args = arguments()
    paths = inputs()
    invalidation(BIN, rebind=True)
    export_guards()
    verify(paths)
    if args.bench:
        filename = "modules-confirm.json" if os.getenv("MODULE_CONFIRM") == "1" else "modules.json"
        measure(args, {k: v[0] for k, v in paths.items()}, cases(paths), filename)
