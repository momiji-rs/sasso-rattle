"""Measure @each loops that become inactive after a map lookup."""
import json
import os
import re
import subprocess as sp
from itertools import product

from scan_bench import (BUILD, ROOT, STOCK, arguments, compare, inputs as previous,
                        measure, probes, run, timed, verify)
from tailguard_spec import MODES

OLD = BUILD / "scan-run"
BIN = BUILD / "tailguard-run"
FRAMEWORKS = ("bootstrap", "bulma", "fontawesome", "large")
INSERT = "$index: m.set($index, $target, $v);"
WORK = {
    "tail_present": (32, "(selected: null)", "$target", ""),
    "tail_insert": (32, "(other: 1)", "$target", INSERT),
    "tail_empty": (32, "()", "$target", INSERT),
    "tail_late": (32, "(other: 1)", "$target", "@if $v == 3 { " + INSERT + " }"),
    "tail_active": (32, "(other: 1)", "$target", ""),
    "tail_short": (2, "(other: 1)", "$target", ""),
    "tail_alias": (32, "(k1: 1)", "$k", ""),
}
CASES = (*FRAMEWORKS, *WORK, "tail_guards", "tail_matrix")


def matrix():
    tests = ("P", "P == false", "P != true", "P != false", "P == true")
    states = ("()", "(other: 0)", "(wanted: null)", "(wanted: false)")
    updates = ("", "$key: other;", "$index: m.set($index, $key, $v);",
               "$index: m.remove($index, $key);", "@if $v == 2 { $key: other; }")
    sources = ("(a: 1, b: 2, c: 3)", "((a 1), (b 2), (c 3))")
    blocks = []
    for test, state, update, items in product(tests, states, updates, sources):
        expr = test.replace("P", "m.has-key($index, $key)")
        blocks.append(f""".case-{len(blocks)} {{
          $index: {state}; $key: wanted;
          @each $k, $v in {items} {{
            @if ({expr}) {{ item: $k $v; {update} }}
          }}
          final: $key m.has-key($index, $key);
        }}""")
    return '@use "sass:map" as m;\n' + "\n".join(blocks), len(blocks)


def inputs():
    paths = previous()
    paths["tail_guards"] = ROOT / "tailguard/guards.scss"
    paths["tail_matrix"] = BUILD / "tail-matrix.scss"
    paths["tail_matrix"].write_text(matrix()[0])
    source = (ROOT / "tailguard/work.scss").read_text()
    for name, (n, state, key, change) in WORK.items():
        path = BUILD / f"{name}.scss"
        items = ", ".join(f"k{i}: {i}" for i in range(1, n + 1))
        path.write_text(source.replace("ITEMS", items).replace("BATCHES", str(2048 // n))
                        .replace("INITIAL", state).replace("KEY", key).replace("UPDATE", change))
        paths[name] = path
    return paths


def error_check():
    failure = ROOT / "tailguard/error.scss"
    dart = json.loads(sp.check_output(["node", ROOT / "lists/oracle.cjs", failure]))

    def fail(binary, mode):
        p = sp.run([BUILD / binary, mode], input=(str(failure) + "\n").encode(), capture_output=True, check=True)
        return p.stdout, p.stderr

    ref = fail("scan-spec", "rows")
    for mode in MODES:
        assert fail("tailguard-spec", mode) == ref
    for line, error in zip(ref[0].decode().splitlines(), dart["errors"], strict=True):
        match = re.match(r'^Err\(Error \{ message: (".*?"), line: (\d+), col: (\d+),', line)
        assert match and json.loads(match[1]) == error[0]
        assert list(map(int, match.groups()[1:])) == error[1:]
    return dict(version=dart["version"], dart=dart["errors"])


def check(paths):
    verify(paths, {})
    rows = {}
    for name, path in paths.items():
        for suffix, style in (("", "expanded"), ("-c", "compressed")):
            css, log = run(OLD, path, "rows" + suffix)
            stock, stderr = run(STOCK, path, "compile" + suffix)
            compare(path, "stock", stock, css)
            compare(path, "stock stderr", stderr, log)
            row = {}
            for mode in MODES:
                out, diagnostics = run(BIN, path, mode + suffix)
                compare(path, mode, css, out)
                compare(path, mode + " stderr", log, diagnostics)
                if name in CASES:
                    row[mode] = probes(path, BUILD / "tailguard-profile", mode + suffix, css)
            if row:
                rows.setdefault(name, {})[style] = row
                if not suffix:
                    print(name, {k: n for k, n in row["stream"].items()
                                 if k.startswith("tail.")}, flush=True)
    result = dict(inputs=len(paths), combinations=matrix()[1], errors=error_check(), cases=rows)
    (BUILD / "tailguard-counts.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"Verified {len(paths)} inputs and one error across all modes in both styles.")


def cases(group):
    if group == "stock":
        for name in FRAMEWORKS:
            yield "stream", name, (STOCK, "compile"), (BIN, "stream")
    elif group == "paired":
        for name in ("bootstrap", "bulma", *WORK):
            modes = MODES[1:] if name == "bulma" else ("both", "stream") if name in WORK else ("stream",)
            for mode in modes:
                yield mode, name, (BIN, "off"), (BIN, mode)
    else:
        for name in (*FRAMEWORKS, *WORK):
            for mode in MODES if name == "bulma" else ("stream",):
                yield mode, name, (OLD, "rows"), (BIN, mode)
        for name in ("bootstrap", "bulma"):
            yield "compressed", name, (OLD, "rows-c"), (BIN, "stream-c")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    if args.bench:
        group = os.getenv("TAIL_GROUP", "previous")
        assert group in ("previous", "stock", "paired")
        workloads = list(cases(group))
        suffix = ""
        if os.getenv("TAIL_CONFIRM") == "1":
            workloads.reverse()
            suffix = "-confirm"
        measure(args, inputs(), workloads, f"tailguard-{group}{suffix}.json", timed)
    else:
        check(inputs())
