"""Track cumulative performance on matched full compiles with hardware counters."""
import json
import os
import subprocess as sp

from audit_inputs import CLEAN
from audit_time import PIN, batch
from pathmemo_bench import BIN, BUILD, OLD, arguments, inputs, run


def capture(args):
    os.sched_setaffinity(0, {args.cpu})
    paths = inputs()
    confirm = os.getenv("PATHMEMO_CONFIRM") == "1"
    cases = ("bootstrap", "bulma", "fontawesome", "large")
    engines = {"stock": CLEAN["stock"], "plans": (OLD, "all"), "bounded": (BIN, "bounded")}
    rows = {}
    for name in reversed(cases) if confirm else cases:
        path = paths[name]
        css, _ = run(CLEAN["stock"][0], path, "compile")
        # Equal batch sizes keep the share of process startup comparable.
        counts = {k: batch(cmd, path, 2, css)["cycles"] for k, cmd in engines.items()}
        n = max(2, min(512, round(200_000_000 / min(counts.values()))))
        samples = {k: [] for k in engines}
        for i in range(2 * args.rounds):
            for key in reversed(engines) if (i + confirm) % 2 else engines:
                samples[key].append(batch(engines[key], path, n, css))
        rows[name] = dict(iterations=n, samples=samples)
        print(name, n, flush=True)
    result = dict(pin=PIN, cpu=args.cpu, rounds=args.rounds, cases=rows,
                  rustc=sp.check_output(["rustc", "-V"], text=True).strip())
    filename = "pathmemo-stock-confirm.json" if confirm else "pathmemo-stock.json"
    (BUILD / filename).write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    capture(arguments())
