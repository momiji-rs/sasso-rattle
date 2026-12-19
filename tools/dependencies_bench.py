"""Compare scalar dependency checks and admission backoff with experiment 30."""
import json
import os
import re
import subprocess as sp

from pathmemo_bench import (BUILD, ROOT, STOCK, arguments, compare, inputs as previous,
                            measure, run, timed, verify)
from partial_bench import probes
from dependencies_spec import MODES

OLD = BUILD / "pathmemo-run"
BIN = BUILD / "dependencies-run"
WORK = {
    "deps_stable": "",
    "deps_periodic": "@if $i % 64 == 0 { $state: $i !global; }",
    "deps_churn": "$state: $i !global;",
}
CASES = ("bootstrap", "bulma", "fontawesome", "large", "memo_changing", "memo_rotate", *WORK)
GUARDS = ("deps_guards", "deps_lexical", "deps_mixed", "deps_recover", "memo_guards", "memo_shadow")


def inputs():
    paths = previous()
    for case in ("guards", "lexical", "mixed", "recover"):
        name = "deps_" + case
        assert name not in paths
        paths[name] = ROOT / "dependencies" / (case + ".scss")
    # Reuse the previous character loop, with its accumulator seeded from
    # a global. All three variants do the same work on a cache miss.
    source = (ROOT / "pathmemo/fold.scss").read_text()
    assert source.count("$total: 0;") == 1
    source = source.replace("$total: 0;", "$total: $state;")
    for name, update in WORK.items():
        assert name not in paths
        path = BUILD / f"{name}.scss"
        path.write_text(source + "$state: 1;\n.test { @for $i from 1 through 1024 { " +
                        update + ' x: score("abcabc"); } }\n')
        paths[name] = path
    return paths


def error_check():
    failure = ROOT / "dependencies/error.scss"
    dart = json.loads(sp.check_output(["node", ROOT / "lists/oracle.cjs", failure]))

    def fail(binary, mode):
        p = sp.run([BUILD / binary, mode], input=(str(failure) + "\n").encode(), capture_output=True, check=True)
        return p.stdout, p.stderr

    ref = fail("pathmemo-spec", "bounded")
    for mode in MODES:
        assert fail("dependencies-spec", mode) == ref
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
                    row[mode] = probes(path, BUILD / "dependencies-profile", mode + suffix, css)
            if row:
                rows.setdefault(name, {})[style] = row
                if not suffix:
                    print(name, {k: n for k, n in row["both"].items()
                                 if k.startswith(("hit.", "stale.", "bypass.", "guarded."))}, flush=True)
    result = dict(inputs=len(paths), errors=error_check(), cases=rows)
    (BUILD / "dependencies-counts.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"Verified {len(paths)} inputs and one error across all modes in both styles.")


def cases():
    for name in CASES:
        for mode in ("watch", "backoff", "both"):
            yield mode, name, (OLD, "bounded"), (BIN, mode)
        if name in ("bootstrap", "bulma", "memo_changing", "deps_churn"):
            yield "base", name, (OLD, "bounded"), (BIN, "base")


def controls():
    # Does the admission policy recover experiment 30's rejection overhead
    # relative to the last compiler without string memoization?
    for name in ("memo_changing", "deps_churn"):
        for mode in ("backoff", "both"):
            yield mode, name, (BUILD / "plans-run", "all"), (BIN, mode)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        confirm = os.getenv("DEPENDENCIES_CONFIRM") == "1"
        control = os.getenv("DEPENDENCIES_CONTROL") == "1"
        workloads = list(controls() if control else cases())
        if confirm:
            workloads.reverse()
        label = "dependencies-control" if control else "dependencies"
        measure(args, paths, workloads, label + ("-confirm" if confirm else "") + ".json", timed)
    else:
        check(paths)
