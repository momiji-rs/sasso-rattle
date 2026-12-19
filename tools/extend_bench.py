"""Isolate registration pruning, ordered batch scheduling and result reuse."""
import json
import os
import subprocess as sp

from extend_cases import BUILD, ROOT, inputs
from output_bench import STOCK, arguments, compare, measure, run, timed

BIN = BUILD / "extend-run"
MODES = ("base", "queue", "prune", "index", "share", "compact", "both")
FIELDS = ("full_batches", "scheduled", "registry_skips", "rule_skips",
          "probes", "hits", "foreign_builds", "foreign_requests")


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
            css, log = run(BIN, path, "audit-both" + suffix)
            compare(path, "counts", stock, css)
            row, = [json.loads(s[7:]) for s in log.splitlines() if s.startswith(b"EXTEND ")]
            counts[name][suffix or "expanded"] = dict(zip(FIELDS, row, strict=True))
    for style in ("expanded", "-c"):
        assert counts["repeated"][style]["hits"] == 511
        assert counts["sparse_512"][style]["full_batches"] == 512**2
        assert counts["sparse_512"][style]["scheduled"] == 512
        assert counts["sparse_4096"][style]["scheduled"] == 4096
        assert counts["late_512"][style]["scheduled"] == 0
        assert counts["chains"][style]["scheduled"] == 192
        assert counts["extend_guards"][style]["foreign_builds"] == 2
    (BUILD / "extend-counts.json").write_text(json.dumps(counts, indent=2) + "\n")
    print(f"Verified {len(paths)} inputs in both styles and seven modes.", flush=True)


def cases(confirm):
    for name in ("bootstrap", "bulma", "fontawesome", "extend_heavy", "chains",
                 "sparse_64", "sparse_256", "sparse_512", "sparse_4096", "late_512", "repeated", "matrix"):
        if name in ("bootstrap", "bulma"):
            modes = ("queue", "prune", "share", "compact", "both")
        elif name == "fontawesome":
            modes = ("both",)
        elif name == "sparse_512":
            modes = ("queue", "prune", "index", "both")
        elif name.startswith(("sparse_", "late_")):
            modes = ("index", "both")
        elif name in ("matrix", "repeated"):
            modes = ("share", "both")
        else:
            modes = ("index", "share", "both")
        for mode in reversed(modes) if confirm else modes:
            yield mode, name, (BIN, "base"), (BIN, mode)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    verify(paths)
    if args.bench:
        confirm = os.getenv("EXTEND_CONFIRM") == "1"
        measure(args, paths, cases(confirm), "extend-confirm.json" if confirm else "extend.json", timed)
