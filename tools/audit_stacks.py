"""Sample Linux user cycles, assigning each stack to just one phase."""
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import re
import subprocess as sp
from tempfile import TemporaryDirectory

from audit_inputs import BUILD, GROUPS, METHODS, STACK, STOCK, compare, inputs, run
from run import arguments

PERIOD = 180001
SYMBOLS = {f"<framework::eval::Evaluator>::{name}": name for name in METHODS}
SYMBOLS.update({f"framework::{mod}{name}": name for mod, name in (
    ("", "compile"), ("", "compile_inner"), ("parser::", "parse_inner"), ("emit::", "emit"),
    ("eval::", "validate_declarations"), ("builtins::", "call_module"), ("builtins::", "call_dispatched"))})
# The optimized wrapper tail-calls the recursive validator.
SYMBOLS["framework::eval::validate_decl_scope"] = "validate_declarations"


def leaf_name(symbol):
    if "0x" in symbol or symbol == "[unknown]":
        return "[unresolved]"
    if "drop_in_place" in symbol:
        return "drop_in_place"
    if symbol.startswith("<hashbrown::") or symbol.startswith("<std::collections::hash"):
        return "HashMap/HashSet"
    return symbol[:180]


def summarize(trace, contexts=False, markers=(), split=None):
    marked = Counter()
    sections = Counter()
    labels = {f"framework::eval::control_flow::mark_{m}": m for m in markers}
    callers = {name: Counter() for name in ("call_function", "run_mixin", "outside")}
    owners = Counter()
    inclusive = Counter()
    hot = defaultdict(Counter)
    total = rooted = call_tree = 0
    for stack in re.split(r"\n\s*\n", trace.strip()):
        if not stack.strip():
            continue
        frames = [line.strip().split(maxsplit=1)[1] for line in stack.splitlines()]
        total += 1
        marks = [SYMBOLS[s] for s in frames if s in SYMBOLS]
        if "compile" not in marks:
            continue
        rooted += 1
        call_tree += "call_function" in marks or "run_mixin" in marks
        owner = METHODS[marks[0]]
        owners[owner] += 1
        if split and owner == split[0]:
            # Classify only within the requested phase. Shared helpers such
            # as parse_list also run during ordinary selector evaluation.
            sections[next((s.rsplit("::", 1)[-1] for s in frames
                           if s.rsplit("::", 1)[-1] in split[1]), "other")] += 1
        if markers:
            marked[next((labels[s.split("::<", 1)[0]] for s in frames
                         if s.split("::<", 1)[0] in labels), "other")] += 1
        if contexts:
            # Frames run leaf to root. A nested function inside a mixin
            # owns its own subtree, even while evaluating call arguments.
            context = next((m for m in marks if m in ("call_function", "run_mixin")), "outside")
            callers[context][owner] += 1
        hot[owner][leaf_name(frames[0])] += 1
        inclusive.update(set(marks))
    if rooted < 1500 or rooted / total < 0.90:
        raise ValueError(f"Insufficient rooted samples {rooted}/{total}")
    assert sum(owners.values()) == rooted
    result = dict(samples=total, rooted=rooted, call_tree=call_tree,
                exclusive={k: owners[k] for k in GROUPS},
                inclusive={m: inclusive[m] for m in METHODS},
                leaf={k: dict(hot[k].most_common(8)) for k in GROUPS})
    if contexts:
        result["contexts"] = {label: {k: c[k] for k in GROUPS} for label, c in callers.items()}
    if split:
        result["sections"] = dict(sections)
    if markers:
        result["marked"] = dict(marked)
    return result


def sample(binary, mode, path, n, css, event="cycles:u", contexts=False, markers=(), split=None):
    with TemporaryDirectory(dir=BUILD) as tmp:
        data = Path(tmp) / "samples"
        p = sp.run(["perf", "record", "-q", "-e", event, "-c", str(PERIOD),
                    "--call-graph", "fp", "--user-callchains", "-o", data, "--",
                    binary, mode, path, str(n)], capture_output=True)
        if p.returncode:
            raise RuntimeError(p.stderr[-1500:])
        compare(path, "perf record", css, p.stdout)
        trace = sp.check_output(["perf", "script", "-i", data, "-F", "ip,sym", "--no-inline"], text=True)
    return dict(iterations=n, **summarize(trace, contexts, markers, split))


def measure(args):
    os.sched_setaffinity(0, {args.cpu})
    paths = inputs()
    timings = json.loads((BUILD / f"audit-time-{args.cpu}.json").read_text())
    cases = {}
    for name in timings["cases"]:
        path = paths[name]
        css, _ = run(STOCK, path, "compile")
        row = {}
        for version in reversed(STACK) if os.getenv("AUDIT_CONFIRM") == "1" else STACK:
            n = timings["cases"][name][version]["iterations"]
            row[version] = sample(*STACK[version], path, max(4, n * 7), css)
            print(name, version, row[version]["rooted"], row[version]["exclusive"], flush=True)
        cases[name] = row
    result = dict(cpu=args.cpu, period=PERIOD, event="cycles:u", cases=cases)
    (BUILD / f"audit-stacks-{args.cpu}.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    measure(arguments())
