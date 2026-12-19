"""Compare closure-local function and mixin plans with experiment 28."""
import json
import os
import re
import subprocess as sp

from lists_bench import (BUILD, ROOT, STOCK, arguments, compare, inputs as previous,
                         measure, run, timed, verify)
from partial_bench import probes
from plans_spec import MODES

OLD = BUILD / "lists-after_cache-run"
BIN = BUILD / "plans-run"
CASES = ("bootstrap", "bulma", "fontawesome", "large", "plans_compose", "plans_each", "plans_guard")


def inputs():
    paths = previous()
    compose, each, guards, late = ((ROOT / "plans" / (n + ".scss")).read_text()
                                  for n in ("compose", "each", "guards", "late-error"))
    fixtures = {
        "plans_compose": compose + """
.test { @for $i from 1 through 1024 {
  content: compose($i, false);
  content: compose($i, $i * 1px, 3);
} }
""",
        "plans_each": each + """
.test { @for $i from 1 through 256 {
  @include batch((a: $i, b: $i, c: $i, d: $i, e: $i, f: $i, g: $i, h: $i));
} }
""",
        "plans_guard": compose + each + guards,
    }
    (BUILD / "plans_error.scss").write_text(each + late)
    for name, source in fixtures.items():
        assert name not in paths
        paths[name] = BUILD / f"{name}.scss"
        paths[name].write_text(source)
    return paths


def error_check():
    failure = BUILD / "plans_error.scss"
    dart = json.loads(sp.check_output(["node", ROOT / "lists/oracle.cjs", failure]))

    def fail(binary, mode):
        p = sp.run([BUILD / binary, mode], input=(str(failure) + "\n").encode(), capture_output=True, check=True)
        return p.stdout, p.stderr

    ref = fail("lists-after_cache-spec", "all")
    for mode in MODES:
        assert fail("plans-spec", mode) == ref
    for line, error in zip(ref[0].decode().splitlines(), dart["errors"], strict=True):
        match = re.match(r'^Err\(Error \{ message: (".*?"), line: (\d+), col: (\d+),', line)
        assert match and json.loads(match[1]) == error[0]
        # The prior compiler reports interpolation failures without a location.
        assert (match[2], match[3]) == ("0", "0")
    return dict(version=dart["version"], dart=dart["errors"], baseline=ref[0].decode().splitlines())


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
                if name in CASES:
                    row[mode] = probes(path, BUILD / "plans-profile", mode + suffix, css)
            if row:
                rows.setdefault(name, {})[style] = row
                if not suffix:
                    print(name, {k: n for k, n in row["all"].items()
                                 if k.startswith(("each.", "render.", "row.", "retry."))}, flush=True)
    result = dict(inputs=len(paths), errors=error_check(), cases=rows)
    (BUILD / "plans-counts.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"Verified {len(paths)} inputs and one error across all modes in both styles.")


def cases():
    for name in CASES[:-1]:
        yield "combined", name, (OLD, "all"), (BIN, "all")
        if name in ("bootstrap", "bulma"):
            yield "overhead", name, (OLD, "all"), (BIN, "off")
            for mode in MODES[1:]:
                yield mode, name, (BIN, "off"), (BIN, mode)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        confirm = os.getenv("PLANS_CONFIRM") == "1"
        workloads = list(cases())
        if confirm:
            workloads.reverse()
        measure(args, paths, workloads, "plans-confirm.json" if confirm else "plans.json", timed)
    else:
        check(paths)
