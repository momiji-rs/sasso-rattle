"""Compare cross-statement fusion with experiment 30."""
import json
import os
import re
import subprocess as sp

from pathmemo_bench import (BUILD, ROOT, STOCK, arguments, compare, inputs as previous,
                            measure, run, timed, verify)
from partial_bench import probes
from contrast_spec import MODES

OLD = BUILD / "pathmemo-run"
BIN = BUILD / "contrast-run"
WORK = {
    "contrast_skip": (32, "0.5", "3"),
    "contrast_mixed": (32, "0.5", "1"),
    "contrast_enter": (32, "0.5", "0"),
    "contrast_short": (2, "0.5", "1"),
    "contrast_miss": (32, "1px", "1"),
}
CASES = ("bootstrap", "bulma", "fontawesome", "large", *WORK)
GUARDS = ("contrast_guards", "contrast_shadow")


def inputs():
    paths = previous()
    assert not set(paths).intersection((*WORK, *GUARDS))
    for case in ("guards", "shadow"):
        paths["contrast_" + case] = ROOT / "contrast" / (case + ".scss")
    source = (ROOT / "contrast/work.scss").read_text()
    for name, (width, value, limit) in WORK.items():
        path = BUILD / f"{name}.scss"
        colors = " ".join(["white", "black"] * (width // 2))
        path.write_text(source.replace("COLORS", colors).replace("INPUT", value)
                        .replace("BATCHES", str(1024 // width)).replace("LIMIT", limit))
        paths[name] = path
    return paths


def error_check():
    failure = ROOT / "contrast/error.scss"
    dart = json.loads(sp.check_output(["node", ROOT / "lists/oracle.cjs", failure]))

    def fail(binary, mode):
        p = sp.run([BUILD / binary, mode], input=(str(failure) + "\n").encode(), capture_output=True, check=True)
        return p.stdout, p.stderr

    ref = fail("pathmemo-spec", "bounded")
    for mode in MODES:
        assert fail("contrast-spec", mode) == ref
    for line, error in zip(ref[0].decode().splitlines(), dart["errors"], strict=True):
        match = re.match(r'^Err\(Error \{ message: (".*?"), line: (\d+), col: (\d+),', line)
        assert match and json.loads(match[1]) == error[0]
        assert list(map(int, match.groups()[1:])) == error[1:]
    return dict(version=dart["version"], dart=dart["errors"])


def boundary():
    # The original compiler differs from Dart Sass at this numeric boundary.
    path = ROOT / "contrast/boundary.scss"
    dart, = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", path]))
    rows = {}
    for style, suffix, oracle in zip(("expanded", "compressed"), ("", "-c"), dart, strict=True):
        stock = run(STOCK, path, "compile" + suffix)
        assert stock[0].decode() != oracle
        assert run(OLD, path, "bounded" + suffix) == stock
        for mode in MODES:
            assert run(BIN, path, mode + suffix) == stock
        rows[style] = dict(dart=oracle, sasso=stock[0].decode(),
                           counts=probes(path, BUILD / "contrast-profile", "pair" + suffix, stock[0]))
    return rows


def check(paths):
    verify(paths, {})
    rows = {}
    for name, path in paths.items():
        for suffix, style in (("", "expanded"), ("-c", "compressed")):
            css, log = run(OLD, path, "bounded" + suffix)
            stock, stderr = run(STOCK, path, "compile" + suffix)
            compare(path, "stock", stock, css)
            compare(path, "stock stderr", stderr, log)
            row = {}
            for mode in MODES:
                out, diagnostics = run(BIN, path, mode + suffix)
                compare(path, mode, css, out)
                compare(path, mode + " stderr", log, diagnostics)
                if name in (*CASES, *GUARDS):
                    row[mode] = probes(path, BUILD / "contrast-profile", mode + suffix, css)
            if row:
                rows.setdefault(name, {})[style] = row
                if not suffix:
                    print(name, {k: n for k, n in row["all"].items()
                                 if k.startswith("contrast.")}, flush=True)
    result = dict(inputs=len(paths), errors=error_check(), boundary=boundary(), cases=rows)
    (BUILD / "contrast-counts.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"Verified {len(paths)} inputs and one error across all modes in both styles.")


def cases():
    for name in CASES:
        variants = MODES if name == "bulma" else ("branch", "pair") if name in WORK else ("pair", "all")
        for mode in variants:
            yield mode, name, (OLD, "bounded"), (BIN, mode)


def controls():
    for name in ("bootstrap", "bulma", "fontawesome", "large"):
        yield "all", name, (STOCK, "compile"), (BIN, "all")


def paired():
    for name in ("bootstrap", "bulma", *WORK):
        yield "pair", name, (BIN, "off"), (BIN, "pair")
        if name == "bulma":
            yield "branch", name, (BIN, "off"), (BIN, "branch")
            yield "all", name, (BIN, "colors"), (BIN, "all")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        confirm = os.getenv("CONTRAST_CONFIRM") == "1"
        control = os.getenv("CONTRAST_CONTROL") == "1"
        same = os.getenv("CONTRAST_PAIRED") == "1"
        assert not (same and control)
        workloads = list(paired() if same else controls() if control else cases())
        if confirm:
            workloads.reverse()
        label = "contrast-paired" if same else "contrast-control" if control else "contrast"
        measure(args, paths, workloads, label + ("-confirm" if confirm else "") + ".json", timed)
    else:
        check(paths)
