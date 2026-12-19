"""Compare ordinary builds, then quantify perturbation from stack sampling builds."""
import json
import os
from pathlib import Path
from statistics import median
import subprocess as sp
from tempfile import TemporaryDirectory

from audit_inputs import BUILD, CASES, CLEAN, STACK, STOCK, compare, inputs, run
from prepare import PIN
from run import arguments


def batch(command, path, n, css):
    with TemporaryDirectory(dir=BUILD) as tmp:
        report = Path(tmp) / "counts"
        p = sp.run(["perf", "stat", "-x,", "-o", report, "-e", "cycles:u,instructions:u",
                    "--", *command, path, str(n)], check=True, capture_output=True)
        compare(path, "perf stat", css, p.stdout)
        events = {cols[2]: int(cols[0]) for line in report.read_text().splitlines()
                  if len(cols := line.split(",")) >= 3 and cols[2] in ("cycles:u", "instructions:u")}
        return dict(us=int(p.stderr.splitlines()[-1]) / n / 1000,
                    cycles=events["cycles:u"] / (n + 1), instructions=events["instructions:u"] / (n + 1))


def measure(args):
    os.sched_setaffinity(0, {args.cpu})
    paths = inputs()
    rows = {}
    confirm = os.getenv("AUDIT_CONFIRM") == "1"
    for name in reversed(CASES) if confirm else CASES:
        path = paths[name]
        css, _ = run(STOCK, path, "compile")
        commands = {**CLEAN, "stock_stack": STACK["stock"], "current_stack": STACK["current"],
                    "stock_thin": (STOCK, "compile")}
        # Count includes one untimed compile in each process. Use the same
        # number of iterations on both sides of each observer comparison.
        counts = {}
        for k, cmd in CLEAN.items():
            trial = batch(cmd, path, 2, css)
            counts[k] = max(2, min(512, round(200_000_000 / trial["cycles"])))
        row = {key: dict(iterations=counts[key.split("_")[0]], samples=[]) for key in commands}
        for i in range(2 * args.rounds):
            for key in reversed(commands) if (i + int(confirm)) % 2 else commands:
                rec = row[key]
                rec["samples"].append(batch(commands[key], path, rec["iterations"], css))
        rows[name] = row
        print(name, {k: round(median(s["us"] for s in v["samples"])) for k, v in row.items()}, flush=True)
    result = dict(pin=PIN, rustc=sp.check_output(["rustc", "-V"], text=True).strip(),
                  cpu=args.cpu, rounds=args.rounds, cases=rows)
    (BUILD / f"audit-time-{args.cpu}.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    measure(arguments())
