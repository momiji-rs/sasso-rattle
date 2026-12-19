"""Exercise transitions across bitset words and both limits on memoization."""
import json
import subprocess as sp

from extend_bench import BIN, FIELDS, BUILD, MODES, ROOT, STOCK, compare, run


def fixtures():
    edge = BUILD / "extend-boundary.scss"
    # The raw target schedules batch 63. Its product must reach 64 and
    # 128 even though neither target occurs in the original rule.
    source = [".start { x: 0; }"]
    hops = {63: ("a", "start"), 64: ("b", "a"), 128: ("end", "b")}
    for i in range(129):
        if i in hops:
            name, target = hops[i]
            source.append(f".{name} {{ @extend .{target}; }}")
        else:
            source.append(f".unused{i} {{ @extend .absent{i} !optional; }}")
    edge.write_text("\n".join(source) + "\n")
    yield edge, {"scheduled": 3, "full_batches": 129}
    cap = BUILD / "extend-cap.scss"
    cap.write_text("""@for $i from 1 through 1025 {
  .cell.v#{$i} { x: $i; }
}
.cell.v1 { x: 1; }
.cell.v1025 { x: 2; }
.other { @extend .cell; }
""")
    yield cap, {"probes": 1027, "hits": 1}
    wide = BUILD / "extend-wide.scss"
    source = []
    for n in (16, 17):
        selectors = ", ".join(f".cell.v{i}" for i in range(n))
        source.extend(f"{selectors} {{ x: {i}; }}" for i in range(2))
    wide.write_text("\n".join(source) + "\n.other { @extend .cell; }\n")
    yield wide, {"probes": 2, "hits": 1}


if __name__ == "__main__":
    for path, checks in fixtures():
        styles, = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", path]))
        for suffix, oracle in zip(("", "-c"), styles, strict=True):
            css, log = run(STOCK, path, "compile" + suffix)
            compare(path, "Dart Sass", oracle.encode(), css)
            for mode in MODES:
                out, stderr = run(BIN, path, mode + suffix)
                compare(path, mode, css, out)
                compare(path, mode + " diagnostics", log, stderr)
            out, log = run(BIN, path, "audit-both" + suffix)
            compare(path, "audit", css, out)
            row, = [json.loads(s[7:]) for s in log.splitlines() if s.startswith(b"EXTEND ")]
            counts = dict(zip(FIELDS, row, strict=True))
            if not checks.items() <= counts.items():
                raise ValueError((path, checks, counts))
        print(path.name, checks)
