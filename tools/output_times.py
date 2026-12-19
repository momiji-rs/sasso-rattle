"""Sample phase times separately from all comparative benchmarks."""
import json
import os
from statistics import median

from function_bench import BIN, BUILD, arguments, compare, fixtures, run

STAGES = ("args", "frame", "selectors", "declarations", "value_write", "extends", "emit")

if __name__ == "__main__":
    args = arguments()
    os.sched_setaffinity(0, {args.cpu})
    paths = fixtures()
    rows = {}
    for name in ("bootstrap", "bulma", "fontawesome", "large", "extend_heavy"):
        path = paths[name]
        css, _ = run(BIN, path, "leaf")
        samples = []
        for _ in range(args.rounds):
            output, stderr = run(BUILD / "output-profile", path, "profile")
            compare(path, name, css, output)
            lines = stderr.decode().splitlines()
            timer, = [s for s in lines if s.startswith("TIMES ")]
            _, total, stages = timer.split(maxsplit=2)
            probes = {key: int(n) for _, n, key in (s.split() for s in lines if s.startswith("probe "))}
            samples.append(dict(total=int(total), **dict(zip(STAGES, json.loads(stages), strict=True))))
        rows[name] = dict(css_bytes=len(css), counts=probes, samples_ns=samples)
        print(name, {k: round(median(s[k]/s["total"] for s in samples)*100, 2) for k in STAGES})
    (BUILD / "output-profile.json").write_text(json.dumps(dict(cpu=args.cpu, cases=rows), indent=2) + "\n")
