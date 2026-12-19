"""Compare checked loop prefixes with experiment 30."""
import json
import os
import re
import subprocess as sp

from pathmemo_bench import (BUILD, ROOT, STOCK, arguments, compare, inputs as previous,
                            measure, run, timed, verify)
from partial_bench import probes
from licm_spec import MODES

OLD = BUILD / "pathmemo-run"
BIN = BUILD / "licm-run"
WORK = {
    "licm_long": (1024, ""),
    "licm_short": (2, ""),
    "licm_late": (1024, "@if $i == 768 { $source: (property: height, class: alt) !global; }"),
    "licm_early": (1024, "@if $i == 1 { $source: (property: height, class: alt) !global; }"),
}
CASES = ("bootstrap", "bulma", "fontawesome", "large", *WORK)
GUARDS = ("licm_guards", "licm_shadow")


def inputs():
    paths = previous()
    assert not set(paths).intersection((*WORK, *GUARDS))
    for case in ("guards", "shadow"):
        paths["licm_" + case] = ROOT / "licm" / (case + ".scss")
    source = (ROOT / "licm/work.scss").read_text()
    for name, (size, update) in WORK.items():
        path = BUILD / f"{name}.scss"
        items = " ".join(map(str, range(1, size + 1)))
        path.write_text(source.replace("ITEMS", items).replace("BATCHES", str(1024 // size))
                        .replace("UPDATE", update))
        paths[name] = path
    return paths


def error_check():
    failure = ROOT / "licm/error.scss"
    dart = json.loads(sp.check_output(["node", ROOT / "lists/oracle.cjs", failure]))

    def fail(binary, mode):
        p = sp.run([BUILD / binary, mode], input=(str(failure) + "\n").encode(), capture_output=True, check=True)
        return p.stdout, p.stderr

    ref = fail("pathmemo-spec", "bounded")
    for mode in MODES:
        assert fail("licm-spec", mode) == ref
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
                    row[mode] = probes(path, BUILD / "licm-profile", mode + suffix, css)
            if row:
                rows.setdefault(name, {})[style] = row
                if not suffix:
                    print(name, {k: n for k, n in row["prefix"].items()
                                 if k.startswith("loop.")}, flush=True)
    result = dict(inputs=len(paths), errors=error_check(), cases=rows)
    (BUILD / "licm-counts.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"Verified {len(paths)} inputs and one error across all modes in both styles.")


def cases():
    for name in CASES:
        for mode in ("first", "prefix"):
            yield mode, name, (OLD, "bounded"), (BIN, mode)
        if name in ("bootstrap", "bulma", "licm_early"):
            yield "off", name, (OLD, "bounded"), (BIN, "off")


def controls():
    for name in ("bootstrap", "bulma", "fontawesome", "large"):
        yield "prefix", name, (STOCK, "compile"), (BIN, "prefix")


def paired():
    # Hold machine code and layout constant while toggling the loop policy.
    for name in ("bootstrap", "bulma", *WORK):
        yield "prefix", name, (BIN, "off"), (BIN, "prefix")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        confirm = os.getenv("LICM_CONFIRM") == "1"
        control = os.getenv("LICM_CONTROL") == "1"
        same = os.getenv("LICM_PAIRED") == "1"
        assert not (same and control)
        workloads = list(paired() if same else controls() if control else cases())
        if confirm:
            workloads.reverse()
        label = "licm-paired" if same else "licm-control" if control else "licm"
        measure(args, paths, workloads, label + ("-confirm" if confirm else "") + ".json", timed)
    else:
        check(paths)
