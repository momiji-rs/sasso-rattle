"""Measure real compiler values, then time each representation independently."""
import json
import os
import subprocess as sp

from template_bench import BUILD, ROOT, STOCK, arguments, compare, fixtures, measure, run, timed

BASE = BUILD / "template-plan"
ENGINES = {k: BUILD / ("value-" + k) for k in ("wide", "middle", "small", "numeric")}


def sizes():
    result = {}
    for variant in ("base", "wide", "middle", "small"):
        text = sp.check_output([BUILD / ("value-size-" + variant)], text=True)
        result[variant] = {k: int(n) for k, n in (s.rsplit(" ", 1) for s in text.splitlines())}
        print(variant, result[variant]["Value"], "bytes", flush=True)
    (BUILD / "value-sizes.json").write_text(json.dumps(result, indent=2) + "\n")


def probes(path, expected):
    counts = {}
    for suffix in ("counts", "numeric-counts"):
        css, log = run(BUILD / ("value-" + suffix), path, "compile")
        compare(path, suffix, expected, css)
        for line in log.decode().splitlines():
            if line.startswith("probe "):
                _, n, key = line.split()
                if key.startswith(("expression.", "clone.", "numeric.")):
                    counts[key.split("/")[0]] = int(n)
    return dict(sorted(counts.items()))


def check(paths, prefix="value"):
    sizes()
    dart = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", *paths.values()]))
    counts = {}
    for (name, path), styles in zip(paths.items(), dart, strict=True):
        for mode, source in zip(("compile", "compile-c"), styles, strict=True):
            stock, stderr = run(STOCK, path, mode)
            oracle = source.encode()
            if (name, mode) == ("bootstrap", "compile-c"):
                banner, sep, body = oracle.partition(b"*/")
                assert sep and banner.count(b"\n") == 4
                oracle = banner.replace(b"\n", b"\n  ") + sep + body
            compare(path, "Dart Sass", oracle, stock)
            for label, binary in {"base": BASE, **ENGINES}.items():
                css, diagnostics = run(binary, path, mode)
                compare(path, label, stock, css)
                compare(path, label + " diagnostics", stderr, diagnostics)
            if mode == "compile":
                counts[name] = probes(path, stock)
    assert counts["value_guards"]["numeric.unitless"] >= 8
    if "arithmetic" in paths:
        assert counts["arithmetic"]["numeric.unitless"] > 0
    (BUILD / f"{prefix}-counts.json").write_text(json.dumps(counts, indent=2) + "\n")
    print(f"Verified {len(paths)} fixtures in both styles on all engines.", flush=True)


def cases(confirm):
    for name in ("bulma", "bootstrap", "fontawesome", "large", "arithmetic"):
        changes = ["wide", "middle", "small", "numeric"] if name in ("bulma", "bootstrap", "large") else ["small", "numeric"]
        for variant in reversed(changes) if confirm else changes:
            first = ENGINES["small"] if variant == "numeric" else BASE
            yield variant, name, (first, "compile"), (ENGINES[variant], "compile")
    for name in ("repeat", "unique", "large_map_literal"):
        yield "small", name, (BASE, "compile"), (ENGINES["small"], "compile")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = fixtures()
    paths["value_guards"] = ROOT / "values/guards.scss"
    check(paths)
    if args.bench:
        confirm = os.getenv("VALUE_CONFIRM") == "1"
        measure(args, paths, cases(confirm), "value-confirm.json" if confirm else "value.json", timed)
