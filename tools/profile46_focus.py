"""Sample the same set of interpreted Sass bodies in experiments 37 and 45."""
import json
import os
from statistics import median
import sys

from audit_inputs import CLEAN, compare, run
from audit_stacks import PERIOD, sample
from audit_time import arguments, batch
from profile32_focus import instrument
from profile46 import BUILD, SOURCES, STACK, VERSIONS, inputs, save

FUNCTIONS = dict(divide="divide", luminance="luminance", replace="str-replace",
                 rfs="rfs-fluid-value", color="bulmaColorLuminance", getvar="getVar",
                 hsla="buildHslaString", brightness="bulmaColorBrightness")
MIXINS = dict(utility="generate-utility", breakpoint="media-breakpoint-up",
              palette="generate-color-palette", register="register-var", group="register-vars",
              scheme="generate-on-scheme-colors")
NAMES = FUNCTIONS | MIXINS


def measure(args):
    os.sched_setaffinity(0, {args.cpu})
    reverse = os.getenv("HOTSPOTS_CONFIRM") == "1"
    files = inputs()
    timing = json.loads((BUILD / f"profile46-time-{args.cpu}.json").read_text())
    cases = {}
    for name in (("bulma", "bootstrap") if reverse else ("bootstrap", "bulma")):
        path = files[name]
        css, _ = run(CLEAN["stock"][0], path, "compile")
        cases[name] = {}
        for key in reversed(VERSIONS) if reverse else VERSIONS:
            binary = BUILD / ("profile38-after" if key == "before" else "profile46-after")
            mode = VERSIONS[key][1]
            for suffix in ("", "-c"):
                ref = run(STACK[key][0], path, mode + suffix)
                marked = run(binary, path, mode + suffix)
                for expected, got in zip(ref, marked, strict=True):
                    compare(path, "marked", expected, got)
            n = timing["cases"][name][key]["iterations"]
            commands = {"stack": STACK[key], "marked": (binary, mode)}
            samples = {k: [] for k in commands}
            for i in range(2 * args.rounds):
                for k in reversed(commands) if (i + reverse) % 2 else commands:
                    samples[k].append(batch(commands[k], path, n, css))
            events = {}
            for event in (("instructions", "cycles") if reverse else ("cycles", "instructions")):
                count = median(s[event] for s in samples["marked"])
                iterations = max(5, int(16000 * PERIOD / count) + 1)
                row = sample(binary, mode, path, iterations, css, event + ":u", markers=tuple(NAMES))
                print(name, key, event, row["marked"], flush=True)
                events[event] = {k: row[k] for k in ("iterations", "samples", "rooted", "marked")}
            cases[name][key] = dict(iterations=n, samples=samples, events=events)
    save(f"focus-{args.cpu}", dict(cpu=args.cpu, period=PERIOD, names=NAMES, cases=cases))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--instrument"]:
        key = sys.argv[2]
        instrument(SOURCES[key], BUILD / f"profile46-{key}-src", NAMES, FUNCTIONS, MIXINS)
    else:
        measure(arguments())
