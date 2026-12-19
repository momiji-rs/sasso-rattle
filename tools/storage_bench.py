"""Measure each AST or Value representation against experiment 16."""
import json
import os
import subprocess as sp

from extend_bench import BUILD, ROOT, STOCK, arguments, compare, inputs as previous, measure, run, timed

BASE = BUILD / "extend-direct"
VARIANTS = ("pairs", "narrow", "both", "freeze", "combined")
ALL_VARIANTS = (*VARIANTS, "once", "pool")
ALL_ENGINES = {"base": BASE, **{v: BUILD / f"storage-{v}-run" for v in ALL_VARIANTS}}
ENGINES = {v: ALL_ENGINES[v] for v in ("base", *VARIANTS)}
CASES = ("bootstrap", "bulma", "fontawesome", "large", "expressions", "collections", "changing", "units")


def inputs():
    paths = previous()
    paths["storage_guards"] = ROOT / "storage/guards.scss"
    expressions = BUILD / "expressions.scss"
    expressions.write_text(".sum {\n" + "".join(
        f" p{i}: ({i}px + 2px) * 3 - 1px;\n" for i in range(4096)) + "}\n")
    paths["expressions"] = expressions
    for name in ("collections", "changing"):
        path = BUILD / f"storage-{name}.scss"
        last = "$i" if name == "changing" else "64px"
        entries = ", ".join(f"k{i}: {i}px" for i in range(1, 64))
        items = ", ".join(f"{i}px" for i in range(1, 64))
        path.write_text(f"""@use "sass:list";
@use "sass:map";
@for $i from 1 through 1024 {{
  $map: ({entries}, k64: {last});
  $list: [{items}, {last}];
  .v-#{{$i}} {{ a: map.get($map, k64); b: list.nth($list, 64); }}
}}
""")
        paths[name] = path
    path = BUILD / "storage-units.scss"
    path.write_text("""@use "sass:math";
@for $i from 1 through 1024 {
  .u-#{$i} {
    h: math.div($i * 2px * 3em, 1em);
    angle: math.acos(0.5);
    w: math.div($i * 3rem, 2);
  }
}
""")
    paths["units"] = path
    return paths


def verify(paths, engines=ENGINES):
    dart = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", *paths.values()]))
    for (name, path), styles in zip(paths.items(), dart, strict=True):
        for suffix, source in zip(("", "-c"), styles, strict=True):
            stock, stderr = run(STOCK, path, "compile" + suffix)
            oracle = source.encode()
            if (name, suffix) == ("bootstrap", "-c"):
                banner, sep, body = oracle.partition(b"*/")
                assert sep and banner.count(b"\n") == 4
                oracle = banner.replace(b"\n", b"\n  ") + sep + body
            if name == "output_guards":
                missing = b"--prefix-b:;" if suffix else b"  --prefix-b: ;\n"
                assert oracle.count(missing) == 1 and missing not in stock
                oracle = oracle.replace(missing, b"")
            compare(path, "Dart Sass", oracle, stock)
            for mode, binary in engines.items():
                css, diagnostics = run(binary, path, "direct" + suffix)
                compare(path, mode, stock, css)
                compare(path, mode + " stderr", stderr, diagnostics)
    print(f"Verified {len(paths)} inputs, two styles, {len(engines)} executables.", flush=True)


def cases(confirm):
    for name in CASES:
        variants = VARIANTS if name in CASES[:3] else {
            "large": ("both", "combined"),
            "expressions": ("pairs", "narrow", "both", "combined"),
            "units": ("narrow", "combined"),
        }.get(name, ("narrow", "freeze", "combined"))
        for v in reversed(variants) if confirm else variants:
            yield v, name, (BASE, "direct"), (ENGINES[v], "direct")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    verify(paths, ENGINES if args.bench else ALL_ENGINES)
    if args.bench:
        confirm = os.getenv("STORAGE_CONFIRM") == "1"
        measure(args, paths, cases(confirm), "storage-confirm.json" if confirm else "storage.json", timed)
