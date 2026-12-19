"""Sample the pinned, unmodified Rust engine. Requires Linux perf."""
import json
import re
import subprocess as sp
import tempfile
from pathlib import Path

from frameworks import PROJECTS, MODULES, STOCK
from runtime import BUILD, PIN, ARENA


def profile(binary, path, iterations):
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        data = Path(tmp) / "samples"
        sp.run(["perf", "record", "-e", "cycles:u", "-c", "500003", "-o", data, "--",
                binary, "compile", path, str(iterations)], stdout=sp.DEVNULL, stderr=sp.PIPE, check=True)
        report = sp.check_output(["perf", "report", "--stdio", "-i", data, "--no-children",
                                  "--sort=symbol", "--show-nr-samples", "--field-separator=|"],
                                 text=True)
    samples = []
    for line in report.splitlines():
        if re.match(r"^\s*\d+\.\d+%", line):
            percent, n, symbol = (s.strip() for s in line.split("|")[:3])
            if "0x" in symbol:
                symbol = "unresolved address"
            samples.append({"self_pct": float(percent.rstrip("%")), "samples": int(n),
                            "symbol": symbol.removeprefix("[.] ")})
    if not samples:
        raise SystemExit("No perf samples")
    return {"iterations": iterations, "top": samples[:12]}


if __name__ == "__main__":
    results = {"sasso": PIN, "period": 500003, "event": "cycles:u",
               "large": profile(ARENA, BUILD / "eval-inputs/generated/large.scss", 180)}
    for name, (pkg, _, entry) in PROJECTS.items():
        n = {"bootstrap": 30, "bulma": 12, "fontawesome": 250}[name]
        results[name] = profile(STOCK, MODULES / pkg / entry, n)
    (BUILD / "runtime-profile.json").write_text(json.dumps(results, indent=2) + "\n")
