"""Add distinct stack frames around selected interpreted Sass bodies for sampling."""
import json
import os
import shutil
from statistics import median
import sys

from audit_inputs import CLEAN, compare, run
from audit_stacks import PERIOD, sample
from audit_time import arguments, batch
from builtin_source import BUILD, replace
from profile32 import STACK, inputs, save

BIN = BUILD / "profile32-marked"
# Instrumentation only. Dispatch by source name without changing evaluator behavior.
NAMES = {"utility": "generate-utility", "palette": "generate-color-palette",
         "divide": "divide", "luminance": "luminance", "color": "bulmaColorLuminance"}


def instrument(source="pathmemo", dest=BUILD / "profile32-marked-src", names=NAMES,
               functions=("divide", "luminance", "color"), mixins=("utility", "palette")):
    shutil.copytree(BUILD / f"audit-{source}-stack-src", dest, dirs_exist_ok=True)
    file = "eval/control_flow.rs"
    for kind, target, labels in (
        ("func", "self.run_fn_body(&func.def.body)", functions),
        ("mixin", "self.exec(&mixin.def.body, parents, sink)", mixins),
    ):
        arms = "".join(f'    "{names[label]}" => mark_{label}(|| {target}),\n' for label in labels)
        replace(dest, file, "let r = " + target + ";",
                f"let r = match {kind}.def.name.as_str() {{\n{arms}    _ => {target},\n}};")
    with (dest / file).open("a") as f:
        for i, label in enumerate(names):
            # Distinct post-call barriers prevent folding and tail calls.
            f.write(f"""
#[inline(never)]
fn mark_{label}<T>(run: impl FnOnce() -> T) -> T {{
    let result = run();
    std::hint::black_box({i}u8);
    result
}}
""")


def measure(args):
    os.sched_setaffinity(0, {args.cpu})
    reverse = os.getenv("HOTSPOTS_CONFIRM") == "1"
    files = inputs()
    timing = json.loads((BUILD / f"profile32-time-{args.cpu}.json").read_text())
    cases = {}
    commands = {"stack": STACK["after"], "marked": (BIN, "bounded")}
    for name in (("bulma", "bootstrap") if reverse else ("bootstrap", "bulma")):
        path = files[name]
        css, _ = run(CLEAN["stock"][0], path, "compile")
        for suffix in ("", "-c"):
            reference = run(STACK["after"][0], path, "bounded" + suffix)
            candidate = run(BIN, path, "bounded" + suffix)
            for expected, got in zip(reference, candidate, strict=True):
                compare(path, "marked", expected, got)
        n = timing["cases"][name]["after"]["iterations"]
        samples = {k: [] for k in commands}
        for i in range(2 * args.rounds):
            for k in reversed(commands) if (i + reverse) % 2 else commands:
                samples[k].append(batch(commands[k], path, n, css))
        events = {}
        for event in (("instructions", "cycles") if reverse else ("cycles", "instructions")):
            count = median(s[event] for s in samples["marked"])
            iterations = max(5, int(16000 * PERIOD / count) + 1)
            row = sample(BIN, "bounded", path, iterations, css, event + ":u", markers=tuple(NAMES))
            print(name, event, row["marked"], flush=True)
            events[event] = {k: row[k] for k in ("iterations", "samples", "rooted", "marked")}
        cases[name] = dict(iterations=n, samples=samples, events=events)
    save(f"focus-{args.cpu}", dict(cpu=args.cpu, period=PERIOD, names=NAMES, cases=cases))


if __name__ == "__main__":
    if sys.argv[1:] == ["--instrument"]:
        instrument()
    else:
        measure(arguments())
