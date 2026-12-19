"""Compare bounded color reuse with experiment 30."""
import json
import os
import re
import subprocess as sp

from pathmemo_bench import (BUILD, ROOT, STOCK, arguments, compare, inputs as previous,
                            measure, run, timed, verify)
from partial_bench import probes
from shades_spec import MODES

OLD = BUILD / "pathmemo-run"
BIN = BUILD / "shades-run"
WORK = {"shades_same": 1, "shades_rotate": 21, "shades_full": 64,
        "shades_limit": 65, "shades_unique": 1024}
CASES = ("bootstrap", "bulma", "fontawesome", "large", *WORK)
GUARDS = ("shades_guards", "shades_shadow")


def inputs():
    paths = previous()
    assert not set(paths).intersection((*WORK, *GUARDS))
    for case in ("guards", "shadow"):
        paths["shades_" + case] = ROOT / "shades" / (case + ".scss")
    source = (ROOT / "shades/work.scss").read_text()
    for name, period in WORK.items():
        path = BUILD / f"{name}.scss"
        path.write_text(source.replace("PERIOD", str(period)))
        paths[name] = path
    return paths


def error_check():
    failure = ROOT / "shades/error.scss"
    dart = json.loads(sp.check_output(["node", ROOT / "lists/oracle.cjs", failure]))

    def fail(binary, mode):
        p = sp.run([BUILD / binary, mode], input=(str(failure) + "\n").encode(), capture_output=True, check=True)
        return p.stdout, p.stderr

    ref = fail("pathmemo-spec", "bounded")
    for mode in MODES:
        assert fail("shades-spec", mode) == ref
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
                    row[mode] = probes(path, BUILD / "shades-profile", mode + suffix, css)
            if row:
                rows.setdefault(name, {})[style] = row
                if not suffix:
                    print(name, {k: n for k, n in row["all"].items()
                                 if k.startswith(("channel.", "shortcut.", "hit."))}, flush=True)
    result = dict(inputs=len(paths), errors=error_check(), cases=rows)
    (BUILD / "shades-counts.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"Verified {len(paths)} inputs and one error across all modes in both styles.")


def cases():
    for name in CASES:
        variants = MODES[1:] if name in ("bulma", *WORK) else ("all",)
        for mode in variants:
            yield mode, name, (OLD, "bounded"), (BIN, mode)
        if name in ("bootstrap", "bulma", "shades_unique"):
            yield "off", name, (OLD, "bounded"), (BIN, "off")


def controls():
    for name in ("bootstrap", "bulma", "fontawesome", "large"):
        yield "all", name, (STOCK, "compile"), (BIN, "all")


def paired():
    for name in ("bootstrap", "bulma", *WORK):
        yield "all", name, (BIN, "off"), (BIN, "all")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        confirm = os.getenv("SHADES_CONFIRM") == "1"
        control = os.getenv("SHADES_CONTROL") == "1"
        same = os.getenv("SHADES_PAIRED") == "1"
        assert not (same and control)
        workloads = list(paired() if same else controls() if control else cases())
        if confirm:
            workloads.reverse()
        label = "shades-paired" if same else "shades-control" if control else "shades"
        measure(args, paths, workloads, label + ("-confirm" if confirm else "") + ".json", timed)
    else:
        check(paths)
