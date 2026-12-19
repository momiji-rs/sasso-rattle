"""Exclusive allocator requests and clone calls in separate observer builds."""
import json

from storage_bench import BASE, BUILD, CASES, ALL_VARIANTS, compare, inputs, run

AREAS = ("compile", "parse", "clone", "extend", "emit", "insert")
COUNTERS = ("calls", "alloc", "requested_bytes", "realloc", "fallback_copy_bytes")
SIZES = ("Stmt", "Expr", "Template", "CallArg", "Value", "List", "Number", "String_Value")


def observe(path, label, expected):
    binary = BUILD / f"storage-{label}-meter"
    css, log = run(binary, path, "direct")
    compare(path, label, expected, css)
    (sizes, areas), = [json.loads(s[8:]) for s in log.splitlines() if s.startswith(b"STORAGE ")]
    totals = {key: sum(col) for key, col in zip(COUNTERS, zip(*areas[1:], strict=True), strict=True)
              if key != "calls"}
    rows = {n: dict(zip(COUNTERS, area, strict=True)) for n, area in zip(AREAS, areas[1:], strict=True)}
    return dict(zip(SIZES, sizes, strict=True)), dict(total=totals, **rows)


if __name__ == "__main__":
    paths = inputs()
    sizes = {}
    data = {}
    for name in CASES:
        path = paths[name]
        css, _ = run(BASE, path, "direct")
        row = {}
        for v in ("base", *ALL_VARIANTS):
            label = "extend-direct" if v == "base" else "storage-" + v
            shape, row[v] = observe(path, label, css)
            if sizes.setdefault(v, shape) != shape:
                raise ValueError(v)
        data[name] = row
        print(name, {k: [v["total"]["alloc"], v["total"]["requested_bytes"]] for k, v in row.items()})
    print(sizes)
    (BUILD / "storage-profile.json").write_text(json.dumps(dict(sizes=sizes, cases=data), indent=2) + "\n")
