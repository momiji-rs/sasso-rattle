"""Split extension work at nested boundaries without charging unrelated selector calls."""
import json
import os
import re
import shutil
from statistics import median
import sys

from audit_inputs import FIELDS, GROUPS, METHODS, compare, run
from audit_stacks import PERIOD, sample
from audit_time import arguments, batch
from builtin_source import BUILD, replace
from profile46 import STACK, VERSIONS, inputs, save

FILES = {
    "eval/mod.rs": ("first_media_error", "rewrite_nodes_scoped", "rank_for", "rewrite_with_scopes",
                    "rewrite_nodes", "extend_selector_list"),
    "selector/parse.rs": ("parse_list",),
    "selector/mod.rs": ("build_extend_plan", "extend_selectors", "extend_complex_breaks", "extend_list_batch",
                        "trim_breaks", "complex_specificity", "complex_is_superselector",
                        "extend_to_fixpoint_inner", "expand_extensions", "extend_component"),
}
STEPS = sum(FILES.values(), ())
BASE = len(GROUPS) + 1


def instrument(kind, source="prune", label="profile46"):
    dest = BUILD / f"{label}-extend-{kind}-src"
    shutil.copytree(BUILD / f"audit-{source}-{kind}-src", dest, dirs_exist_ok=True)
    meter = kind == "meter"
    if meter:
        replace(dest, "framework.rs", f"const GROUPS:usize={BASE}; const METHODS:usize={len(METHODS)};",
                f"const GROUPS:usize={BASE + len(STEPS)}; const METHODS:usize={len(METHODS) + len(STEPS)};")
    for file, names in FILES.items():
        source = (dest / file).read_text()
        for name in names:
            match, = re.finditer(r"(?m)^ *(?:pub(?:\(\w+\))? )?fn " + name + r"\(", source)
            if meter:
                start = source.index("{", match.end()) + 1
                index = STEPS.index(name)
                anchor = GROUPS.index("extend") + 1
                extra = f"""
    let _segment = (crate::OWNER.get() == {anchor} || crate::OWNER.get() >= {BASE})
        .then(|| crate::Phase::enter({BASE+index}, {len(METHODS)+index}));"""
                source = source[:start] + extra + source[start:]
            else:
                source = source[:match.start()] + "#[inline(never)]\n" + source[match.start():]
        (dest / file).write_text(source)


def measure(args):
    os.sched_setaffinity(0, {args.cpu})
    paths = inputs()
    reverse = os.getenv("HOTSPOTS_CONFIRM") == "1"
    binary = BUILD / "profile46-extend-stack"
    mode = VERSIONS["after"][1]
    commands = {"stack": STACK["after"], "detail": (binary, mode)}
    result = {}
    names = ("bootstrap", "bulma", "extend_heavy")
    for name in reversed(names) if reverse else names:
        path = paths[name]
        details = {}
        for suffix, style in (("-c", "compressed"), ("", "expanded")):
            css, log = run(VERSIONS["after"][0], path, mode + suffix)
            assert run(binary, path, mode + suffix) == (css, log)
            output, raw = run(BUILD / "profile46-extend-meter", path, mode + suffix)
            line, = (s for s in raw.splitlines(keepends=True) if s.startswith(b"TRAFFIC "))
            compare(path, "detail", css, output)
            compare(path, "diagnostics", log, raw.replace(line, b"", 1))
            traffic, calls, _ = json.loads(line.removeprefix(b"TRAFFIC "))
            rows = [traffic[GROUPS.index("extend")+1], *traffic[BASE:]]
            details[style] = dict(calls=dict(zip(STEPS, calls[len(METHODS):], strict=True)),
                                  costs={k: dict(zip(FIELDS, r, strict=True))
                                         for k, r in zip(("other", *STEPS), rows, strict=True)})
        samples = {k: [] for k in commands}
        for i in range(2 * args.rounds):
            for key in reversed(commands) if (i + reverse) % 2 else commands:
                samples[key].append(batch(commands[key], path, 3, css))
        events = {}
        for event in (("instructions", "cycles") if reverse else ("cycles", "instructions")):
            count = median(s[event] for s in samples["detail"])
            n = max(5, int(18000 * PERIOD / count) + 1)
            row = sample(binary, mode, path, n, css, event + ":u", split=("extend", STEPS))
            print(name, event, row["sections"], flush=True)
            events[event] = dict(iterations=n, samples=row["samples"], rooted=row["rooted"],
                                 extend=row["exclusive"]["extend"], sections=row["sections"])
        result[name] = dict(details=details, samples=samples, events=events)
    save(f"extend-{args.cpu}", dict(cpu=args.cpu, period=PERIOD, rounds=args.rounds, cases=result))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    if sys.argv[1:2] == ["--instrument"]:
        instrument(sys.argv[2])
    else:
        measure(arguments())
