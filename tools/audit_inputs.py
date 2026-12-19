"""Verify all observers and collect exclusive allocator traffic."""
import json

from audit_source import BUILD, GROUPS, METHODS
from directory_bench import inputs
from storage_bench import STOCK, compare, run, verify

CASES = ("bootstrap", "bulma", "fontawesome", "large", "extend_heavy", "outer_write")
CLEAN = {"stock": (BUILD / "audit-stock", "compile"), "current": (BUILD / "directory-run", "expand")}
STACK = {k: (BUILD / f"audit-{k}-stack", v[1]) for k, v in CLEAN.items()}
METER = {k: (BUILD / f"audit-{k}-meter", v[1]) for k, v in CLEAN.items()}
FIELDS = ("alloc", "bytes", "realloc", "copy_bytes")


def unpack(line):
    data, calls, kinds = json.loads(line.removeprefix(b"TRAFFIC "))
    assert not any(data[0])
    phases = {name: dict(zip(FIELDS, row, strict=True)) for name, row in zip(GROUPS, data[1:], strict=True)}
    total = {k: sum(row[k] for row in phases.values()) for k in FIELDS}
    entries = dict(zip(METHODS, calls, strict=True))
    assert entries["compile"] == entries["compile_inner"] == entries["emit"] == 1
    return dict(total=total, by_phase=phases, calls=entries, bare_calls=kinds[0], qualified_calls=kinds[1])


def check(paths):
    verify(paths, {})
    results = {}
    for name, path in paths.items():
        for suffix, style in (("", "expanded"), ("-c", "compressed")):
            css, log = run(STOCK, path, "compile" + suffix)
            row = {}
            for group in (CLEAN, STACK, METER):
                for version, (binary, mode) in group.items():
                    output, diagnostics = run(binary, path, mode + suffix)
                    compare(path, binary.name, css, output)
                    if group is METER:
                        line, = (s for s in diagnostics.splitlines(keepends=True) if s.startswith(b"TRAFFIC "))
                        diagnostics = diagnostics.replace(line, b"", 1)
                        if name in CASES:
                            row[version] = unpack(line)
                    compare(path, binary.name + " stderr", log, diagnostics)
            if name in CASES:
                results.setdefault(name, {})[style] = row
                print(name, style, {k: v["total"]["bytes"] for k, v in row.items()}, flush=True)
    data = dict(inputs=list(paths), cases=results)
    (BUILD / "audit-traffic.json").write_text(json.dumps(data, indent=2) + "\n")
    print(f"Checked {len(paths)} inputs in both styles across six builds.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    check(inputs())
