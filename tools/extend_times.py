"""Measure nested regions with exclusive timers in the observer executable."""
import json
import os
from statistics import median

from extend_cases import BUILD, inputs
from output_bench import BIN, arguments, compare, run

STAGES = ("checks", "scope", "closure", "parse", "dispatch", "batch", "fixpoint", "trim", "media")

if __name__ == "__main__":
    args = arguments()
    os.sched_setaffinity(0, {args.cpu})
    paths = inputs()
    rows = {}
    for name in ("bootstrap", "bulma", "fontawesome", "extend_heavy", "sparse_64", "sparse_256",
                 "sparse_512", "chains", "repeated", "matrix"):
        path = paths[name]
        css, _ = run(BIN, path, "pair")
        samples = []
        for _ in range(args.rounds):
            output, stderr = run(BUILD / "extend-profile", path, "pair")
            compare(path, "observer", css, output)
            total, times, calls = next(json.loads(s[8:]) for s in stderr.splitlines() if s.startswith(b"REGIONS "))
            samples.append(dict(total=total, extend=sum(times), **dict(zip(STAGES, times, strict=True))))
        rows[name] = dict(counts=dict(zip(STAGES, calls, strict=True)), samples_ns=samples)
        print(name, round(median(s["extend"] for s in samples)/1e6, 2), "ms",
              {k: round(median(s[k]/s["extend"] for s in samples)*100, 1) for k in STAGES}, flush=True)
    (BUILD / "extend-profile.json").write_text(json.dumps(dict(cpu=args.cpu, cases=rows), indent=2) + "\n")
