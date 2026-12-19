"""Compare fresh template plans and a forced inline of Value::without_slash."""
import json
import os
import subprocess as sp

from builtin_bench import BUILD, ROOT, STOCK, inputs, run
from frameworks import timed
from runtime import arguments, compare, measure

HYBRID = BUILD / "builtin-hybrid"
ENGINES = {k: BUILD / f"template-{k}" for k in ("inline", "plan", "combined")}


def fixtures():
    paths = inputs()
    paths.update(tokens=ROOT / "templates/tokens.scss", template_guards=ROOT / "templates/guards.scss")
    folder = BUILD / "template-cases"
    folder.mkdir(exist_ok=True)
    (folder / "_settings.scss").write_bytes((ROOT / "templates/_settings.scss").read_bytes())
    head, marker, _ = paths["tokens"].read_text().partition("$last: null;")
    assert marker
    path = folder / "declarations.scss"
    path.write_text(head + """.card {
  @for $i from 1 through 2000 {
    --color-#{$i}: #{token($i, "shade-", "-ink")};
  }
}
""")
    paths["declarations"] = path
    return paths


def verify(paths):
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
            for engine, binary in {"hybrid": HYBRID, **ENGINES}.items():
                css, diagnostics = run(binary, path, mode)
                compare(path, engine, stock, css)
                compare(path, engine + " stderr", stderr, diagnostics)
            if mode == "compile":
                css, log = run(BUILD / "template-counts", path, mode)
                compare(path, "probes", stock, css)
                counts[name] = {key: int(n) for _, n, key in
                                (s.split() for s in log.decode().splitlines() if s.startswith("probe "))
                                if key.startswith(("template.", "fused."))}
    assert counts["tokens"] == {"fused.token/3": 5000}
    assert counts["declarations"] == {"fused.token/3": 2000}
    assert sum(n for key, n in counts["bulma"].items() if key.startswith("fused.")) == 11854
    assert counts["template_guards"].get("fused.token/1") == 4
    assert all("capture" not in k and "dynamic" not in k for k in counts["template_guards"])
    (BUILD / "template-counts.json").write_text(json.dumps(counts, indent=2) + "\n")
    print(f"Verified {len(paths)} fixtures, both styles, CSS, compiler diagnostics and plan counters.", flush=True)


def cases(confirm):
    for name in ("bulma", "bootstrap", "fontawesome", "tokens", "declarations"):
        variants = ("plan", "inline", "combined") if name in ("bulma", "bootstrap") else ("plan", "combined")
        for variant in reversed(variants) if confirm else variants:
            yield variant, name, (HYBRID, "compile"), (ENGINES[variant], "compile")
        if name in ("bulma", "bootstrap", "fontawesome"):
            yield "stock", name, (STOCK, "compile"), (ENGINES["combined"], "compile")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = fixtures()
    verify(paths)
    if args.bench:
        confirm = os.getenv("TEMPLATE_CONFIRM") == "1"
        measure(args, paths, cases(confirm), "template-confirm.json" if confirm else "template.json", timed)
