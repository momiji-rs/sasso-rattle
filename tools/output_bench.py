"""Compare selector filtering, mixin templates and packed declarations."""
import json
import os
import subprocess as sp

from function_bench import BUILD, ROOT, STOCK, arguments, compare, fixtures, measure, run, timed

BIN = BUILD / "output-run"
MODES = ("base", "select", "mixin", "write", "pair", "all")
FIELDS = ("skipped", "includes", "declarations", "runs", "fallback", "candidates")


def inputs():
    paths = fixtures()
    paths.update(batch=ROOT / "output/batch.scss", output_guards=ROOT / "output/guards.scss")
    return paths


def verify(paths):
    dart = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", *paths.values()]))
    counts = {}
    for (name, path), styles in zip(paths.items(), dart, strict=True):
        counts[name] = {}
        for suffix, source in zip(("", "-c"), styles, strict=True):
            stock, stderr = run(STOCK, path, "compile" + suffix)
            oracle = source.encode()
            if (name, suffix) == ("bootstrap", "-c"):
                banner, sep, body = oracle.partition(b"*/")
                assert sep and banner.count(b"\n") == 4
                oracle = banner.replace(b"\n", b"\n  ") + sep + body
            if name == "output_guards":
                # Dart Sass 1.104.1, 2026-12-19. Stock drops an empty
                # interpolation with a dynamically named custom property.
                missing = b"--prefix-b:;" if suffix else b"  --prefix-b: ;\n"
                assert oracle.count(missing) == 1 and missing not in stock
                oracle = oracle.replace(missing, b"")
            compare(path, "Dart Sass", oracle, stock)
            for mode in MODES:
                css, diagnostics = run(BIN, path, mode + suffix)
                compare(path, mode, stock, css)
                compare(path, mode + " stderr", stderr, diagnostics)
            css, log = run(BIN, path, "audit-all" + suffix)
            compare(path, "counts", stock, css)
            row, = [json.loads(s[7:]) for s in log.splitlines() if s.startswith(b"OUTPUT ")]
            counts[name][suffix or "expanded"] = dict(zip(FIELDS, row, strict=True))
    for style in ("expanded", "-c"):
        assert counts["bootstrap"][style]["skipped"] == 2036
        assert counts["bulma"][style]["includes"] == 5616
        assert counts["output_guards"][style]["includes"] == 4
        assert counts["output_guards"][style]["fallback"] == 1
        assert counts["batch"][style]["runs"] == 1
        assert counts["batch"][style]["declarations"] == 5000
    (BUILD / "output-counts.json").write_text(json.dumps(counts, indent=2) + "\n")
    print(f"Verified {len(paths)} inputs in both styles and six modes.", flush=True)


def cases(confirm):
    for name in ("bootstrap", "bulma", "fontawesome", "large", "extend_heavy", "batch"):
        modes = {
            "bootstrap": ("select", "write", "pair", "all"),
            "bulma": ("select", "mixin", "write", "pair", "all"),
            "batch": ("mixin", "write", "all"),
            "extend_heavy": ("select", "all"),
        }.get(name, ("write", "all"))
        for mode in reversed(modes) if confirm else modes:
            yield mode, name, (BIN, "base"), (BIN, mode)
        if name in ("bulma", "bootstrap", "batch"):
            yield "all-c", name, (BIN, "base-c"), (BIN, "all-c")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    verify(paths)
    if args.bench:
        confirm = os.getenv("OUTPUT_CONFIRM") == "1"
        measure(args, paths, cases(confirm), "output-confirm.json" if confirm else "output.json", timed)
