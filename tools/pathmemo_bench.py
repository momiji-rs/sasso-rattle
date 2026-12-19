"""Measure path-sensitive string memoization against experiment 29."""
import json
import os
import re
import subprocess as sp

from plans_bench import (BUILD, ROOT, STOCK, arguments, compare, inputs as previous,
                         measure, run, timed, verify)
from partial_bench import probes
from pathmemo_spec import MODES

OLD = BUILD / "plans-run"
BIN = BUILD / "pathmemo-run"
FOLDS = {
    "memo_same": "abcabc",
    "memo_rotate": "abcabc#{$i % 21}",
    "memo_unique": "abcabc#{$i}",
    "memo_limit": "abcabc#{$i % 33}",
}
CASES = ("bootstrap", "bulma", "fontawesome", "large", *FOLDS, "memo_changing")
GUARDS = ("memo_guards", "memo_shadow")


def inputs():
    paths = previous()
    assert not set(paths).intersection((*FOLDS, "memo_changing", *GUARDS))
    for case in ("guards", "shadow", "changing"):
        paths["memo_" + case] = ROOT / "pathmemo" / (case + ".scss")
    source = (ROOT / "pathmemo/fold.scss").read_text()
    for name, text in FOLDS.items():
        path = BUILD / f"{name}.scss"
        path.write_text(source + '.test { @for $i from 1 through 1024 { x: score("' + text + '"); } }\n')
        paths[name] = path
    return paths


def error_check():
    failure = ROOT / "pathmemo/error.scss"
    dart = json.loads(sp.check_output(["node", ROOT / "lists/oracle.cjs", failure]))

    def fail(binary, mode):
        p = sp.run([BUILD / binary, mode], input=(str(failure) + "\n").encode(), capture_output=True, check=True)
        return p.stdout, p.stderr

    ref = fail("plans-spec", "all")
    for mode in MODES:
        assert fail("pathmemo-spec", mode) == ref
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
            css, log = run(OLD, path, "all" + suffix)
            stock, stderr = run(STOCK, path, "compile" + suffix)
            compare(path, "stock", stock, css)
            compare(path, "stock stderr", stderr, log)
            row = {}
            for mode in MODES:
                out, diagnostics = run(BIN, path, mode + suffix)
                compare(path, mode, css, out)
                compare(path, mode + " stderr", log, diagnostics)
                if name in (*CASES, *GUARDS):
                    row[mode] = probes(path, BUILD / "pathmemo-profile", mode + suffix, css)
            if row:
                rows.setdefault(name, {})[style] = row
                if not suffix:
                    print(name, {k: n for k, n in row["bounded"].items()
                                 if k.startswith(("hit.", "stored.", "rejected.", "full."))}, flush=True)
    result = dict(inputs=len(paths), errors=error_check(), cases=rows)
    (BUILD / "pathmemo-counts.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"Verified {len(paths)} inputs and one error across all modes in both styles.")


def cases():
    for name in CASES:
        yield "bounded", name, (OLD, "all"), (BIN, "bounded")
        if name in ("bootstrap", "bulma", *FOLDS):
            yield "one", name, (OLD, "all"), (BIN, "one")
        if name in ("bootstrap", "bulma"):
            yield "overhead", name, (OLD, "all"), (BIN, "off")
            yield "enabled", name, (BIN, "off"), (BIN, "bounded")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        confirm = os.getenv("PATHMEMO_CONFIRM") == "1"
        workloads = list(cases())
        if confirm:
            workloads.reverse()
        measure(args, paths, workloads, "pathmemo-confirm.json" if confirm else "pathmemo.json", timed)
    else:
        check(paths)
