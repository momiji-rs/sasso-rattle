"""Revisit the six experiment 21 profiles with matched observers and phase boundaries."""
import json
import os
import subprocess as sp

from audit_inputs import BUILD, CASES, CLEAN, unpack, compare, run, verify
from audit_stacks import PERIOD, sample
from audit_time import PIN, arguments, batch
from dimensions_bench import ENGINES, inputs

VERSIONS = {"before": CLEAN["current"], "after": (ENGINES["single"], "all")}
SOURCES = {"before": "current", "after": "dimensions"}
EVENTS = ("cycles:u", "instructions:u")


def observers(kind, versions=VERSIONS, sources=SOURCES):
    return {key: (BUILD / f"audit-{source}-{kind}", versions[key][1])
            for key, source in sources.items()}


STACK = observers("stack")
METER = observers("meter")


def save(name, result):
    (BUILD / f"hotspots-{name}.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


def check(paths, versions=VERSIONS, stack=STACK, meter=METER, save=save):
    verify(paths, {})
    cases = {}
    for name, path in paths.items():
        for suffix, style in (("", "expanded"), ("-c", "compressed")):
            css, log = run(CLEAN["stock"][0], path, "compile" + suffix)
            for family in (versions, stack, meter):
                for version, (binary, mode) in family.items():
                    output, diagnostics = run(binary, path, mode + suffix)
                    compare(path, binary.name, css, output)
                    if family is meter:
                        line, = (s for s in diagnostics.splitlines(keepends=True) if s.startswith(b"TRAFFIC "))
                        diagnostics = diagnostics.replace(line, b"", 1)
                        if name in CASES:
                            cases.setdefault(name, {}).setdefault(style, {})[version] = unpack(line)
                    compare(path, binary.name + " stderr", log, diagnostics)
        if name in CASES:
            print(name, [v["calls"]["eval_expr_inner"] for v in cases[name]["expanded"].values()], flush=True)
    save("traffic", dict(inputs=list(paths), cases=cases))
    print(f"Verified {len(paths)} inputs in both styles across six builds.", flush=True)


def measure(args, paths, versions=VERSIONS, stack=STACK, save=save, contexts=False):
    os.sched_setaffinity(0, {args.cpu})
    reverse = os.getenv("HOTSPOTS_CONFIRM") == "1"
    commands = {"stock": CLEAN["stock"], **versions, **{k + "_stack": v for k, v in stack.items()}}
    data = {}
    for name in reversed(CASES) if reverse else CASES:
        path = paths[name]
        css, _ = run(*stock_args(path))
        rows = {}
        for key, cmd in commands.items():
            if key.endswith("_stack"):
                count = rows[key.removesuffix("_stack")]["iterations"]
            else:
                trial = batch(cmd, path, 2, css)
                count = max(2, min(512, round(200_000_000 / trial["cycles"])))
            rows[key] = dict(iterations=count, samples=[])
        for i in range(2 * args.rounds):
            for key in reversed(commands) if (i + reverse) % 2 else commands:
                row = rows[key]
                row["samples"].append(batch(commands[key], path, row["iterations"], css))
        data[name] = rows
        print("timed", name, flush=True)
    save(f"time-{args.cpu}", dict(cpu=args.cpu, pin=PIN, rounds=args.rounds, cases=data,
                                  rustc=sp.check_output(["rustc", "-V"], text=True).strip()))
    stacks = {}
    for name, rows in data.items():
        path = paths[name]
        css, _ = run(*stock_args(path))
        result = {}
        for event in reversed(EVENTS) if reverse else EVENTS:
            result[event] = {}
            for key in reversed(stack) if reverse else stack:
                # Aim for at least 8k samples even on low-IPC runs.
                metric = event.split(":")[0]
                per_compile = min(s[metric] for s in rows[key + "_stack"]["samples"])
                n = max(4, rows[key]["iterations"] * 7, int(8000 * PERIOD / per_compile) + 1)
                row = sample(*stack[key], path, n, css, event, contexts=contexts)
                print(name, event, key, row["rooted"], flush=True)
                result[event][key] = row
        stacks[name] = result
    save(f"stacks-{args.cpu}", dict(cpu=args.cpu, period=PERIOD, cases=stacks))


def stock_args(path):
    return CLEAN["stock"][0], path, "compile"


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        measure(args, paths)
    else:
        check(paths)
