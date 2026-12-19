"""Compare parse-time filtering and direct operator selection against experiment 24."""
import json
import os
import subprocess as sp

from dispatch_spec import VARIANTS
from fusion_bench import (BIN as OLD, BUILD, MATRIX, ROOT, STOCK, arguments, compare, inputs as previous,
                          measure, probes, run, timed, verify)
from storage_profile import SIZES

ENGINES = {v: BUILD / f"dispatch-{v}-run" for v in VARIANTS}
REPLAY = {v: BUILD / f"dispatch-{v}-replay" for v in ("fusion", "dispatch")}
CASES = (*MATRIX, "cold", "miss", "variable_units")
PARSE = ("bootstrap", "bulma", "fontawesome", "large", "cold")


def inputs():
    paths = previous()
    assert not paths.keys() & {"cold", "miss", "variable_units", "dispatch_changing"}
    paths["dispatch_changing"] = ROOT / "dispatch/changing.scss"
    cases = {
        "cold": '$x: 5;\n' + '$y: $x == 1px; $z: ($x + 3) * 2;\n' * 1024 + '.out {a:$y;b:$z}',
        "miss": '$x: 3px; $v: 0; @for $i from 1 through 4096 { $v: $x + 2px; } .out{a:$v}',
        "variable_units": '$x: 3px; $y: 2px; $v: 0; @for $i from 1 through 4096 { $v: $x + $y; } .out{a:$v}',
    }
    for name, src in cases.items():
        path = BUILD / f"dispatch-{name}.scss"
        path.write_text(src + "\n")
        paths[name] = path
    return paths


def meter(path, variant, expected):
    css, log = run(BUILD / f"storage-{variant}-meter", path, "all")
    compare(path, variant, expected, css)
    (sizes, areas), = [json.loads(s[8:]) for s in log.splitlines() if s.startswith(b"STORAGE ")]
    return dict(sizes=dict(zip(SIZES, sizes, strict=True)), parse_calls=areas[2][0],
                parse_allocs=areas[2][1], parse_bytes=areas[2][2],
                allocs=sum(a[1] for a in areas[1:]), requested=sum(a[2] for a in areas[1:]))


def observe(path, expected):
    row = {}
    for v, replay in REPLAY.items():
        record, _ = run(replay, path, "all")
        files, size, statements, digest = map(int, record.split())
        memory = meter(path, v, expected)
        assert files == memory["parse_calls"]
        events = probes(path, BUILD / f"dispatch-{v}-audit", "audit-all", expected)
        binary = {k[7:-2]: n for k, n in events.items() if k.startswith("binary.")}
        hits = {k: n for k, n in events.items() if not k.startswith(("binary.", "fallback."))}
        misses = {k[9:-2]: n for k, n in events.items() if k.startswith("fallback.")}
        if v == "dispatch":
            assert sum(misses.values()) + hits.get("numeric.unitless/2", 0) == binary.get("numeric", 0)
        row[v] = dict(fallback=misses, inputs=[files, size, statements, digest], memory=memory, binary=binary, hits=hits)
    a, b = row.values()
    assert a["inputs"] == b["inputs"] and a["hits"] == b["hits"], path
    assert sum(a["binary"].values()) == sum(b["binary"].values()), path
    print(path.name, b["binary"], b["hits"], flush=True)
    return row


def check(paths):
    verify(paths, {})
    rows = {}
    for name, path in paths.items():
        for suffix in ("", "-c"):
            css, log = run(OLD, path, "all" + suffix)
            stock, stderr = run(STOCK, path, "compile" + suffix)
            compare(path, "stock", stock, css)
            compare(path, "stock stderr", stderr, log)
            for v, binary in ENGINES.items():
                out, diagnostics = run(binary, path, "all" + suffix)
                compare(path, v, css, out)
                compare(path, v + " stderr", log, diagnostics)
            if not suffix and name in (*CASES, "dispatch_changing", "fusion_guards", "fusion_shadow"):
                rows[name] = observe(path, css)
                for v, binary in ENGINES.items():
                    assert probes(path, binary, "audit-all", css) == {
                        k: n for k, n in rows[name]["fusion"]["hits"].items() if k.startswith("fused.")}
    data = (str(ROOT / "fusion/late-error.scss") + "\n").encode()

    def fail(binary):
        p = sp.run([BUILD / binary, "all"], input=data, capture_output=True, check=True)
        lines = p.stdout.splitlines()
        assert len(lines) == 2 and all(line.startswith(b"Err(") for line in lines)
        return p.stdout, p.stderr

    ref = fail("fusion-spec")
    assert all(fail(f"dispatch-{v}-spec") == ref for v in ENGINES)
    (BUILD / "dispatch-counts.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(f"Verified {len(paths)} inputs and a late error in both styles with both drivers.")


def cases():
    for name in CASES:
        for v, binary in ENGINES.items():
            yield v, name, (OLD, "all"), (binary, "all")
        if name in PARSE:
            yield "parse", name, (REPLAY["fusion"], "all"), (REPLAY["dispatch"], "all")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        confirm = os.getenv("DISPATCH_CONFIRM") == "1"
        workloads = list(cases())
        if confirm:
            workloads.reverse()
        measure(args, paths, workloads, "dispatch-confirm.json" if confirm else "dispatch.json", timed)
    else:
        check(paths)
