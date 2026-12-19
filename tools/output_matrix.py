"""Stress selector prefiltering against actual matches and near misses."""
import json
import subprocess as sp

from output_bench import BIN, BUILD, ROOT, STOCK, MODES, compare, run


def inputs():
    path = BUILD / "output-matrix.scss"
    rules = []
    for i in range(32):
        # Registered before, between and after rules that might be affected.
        if i in (0, 16, 31):
            rules += [f".extra{i} {{ @extend .target; }}"]
        for atom in (".target", ".targeted", ".non-target", "#target", "target", "%slot"):
            for selector in (atom, atom + ":hover", f".ancestor {atom}.child", f"section{atom}" if atom[0] in ".#" else f"{atom}.mod",
                             f".parent > {atom}", f".left, {atom}", f".box:not({atom})"):
                rules.append(f"{selector} {{ a: {i} !important; b: {i}px; }}")
    rules.append(".slot { @extend %slot; }")
    path.write_text("\n".join(rules) + "\n")
    return path, len(rules)


if __name__ == "__main__":
    path, n = inputs()
    styles, = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", path]))
    rows = {"rules": n}
    for suffix, oracle in zip(("", "-c"), styles, strict=True):
        css, stderr = run(STOCK, path, "compile" + suffix)
        compare(path, "Dart Sass", oracle.encode(), css)
        for mode in MODES:
            out, log = run(BIN, path, mode + suffix)
            compare(path, mode, css, out)
            compare(path, mode + " diagnostics", stderr, log)
        out, log = run(BIN, path, "audit-all" + suffix)
        compare(path, "audit", css, out)
        counters, = [json.loads(s[7:]) for s in log.splitlines() if s.startswith(b"OUTPUT ")]
        if not 0 < counters[0] < counters[5]:
            raise SystemExit("Expected both selector paths")
        rows[suffix or "expanded"] = dict(css_bytes=len(css), skipped=counters[0], candidates=counters[5])
    print(rows)
    (BUILD / "output-matrix.json").write_text(json.dumps(rows, indent=2) + "\n")
