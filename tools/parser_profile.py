"""Measure uncached application actions with the Rattle standard library cached."""
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
from time import perf_counter

from prepare import BUILD, ROOT, PIN


def measure():
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        prefix = "//" + str(Path(tmp).relative_to(ROOT))
        for crate in ("cursor", "parsebench"):
            copy = Path(tmp) / crate
            shutil.copytree(ROOT / crate, copy)
            rules = copy / "BUILD.bazel"
            rules.write_text(rules.read_text().replace('"//', '"' + prefix + '/'))
        profile = BUILD / "parser-profile.gz"
        start = perf_counter()
        sp.run([os.environ.get("BAZEL", "bazel"), "build", f"--profile={profile}",
                prefix + "/parsebench:parsebench_proved"], cwd=ROOT, check=True)
        elapsed = perf_counter() - start
        with gzip.open(profile) as stream:
            events = json.load(stream)["traceEvents"]
        actions = {}
        for event in events:
            name = event.get("name", "")
            if event.get("cat") == "action processing" and prefix + "/" in name:
                actions[name.replace(prefix + "/", "//")] = event["dur"] / 1e6
        for stage in ("theorem", "verdict"):
            if f"Checking the {stage} of //parsebench:parsebench_proved" not in actions:
                raise SystemExit(f"Missing {stage} action. Inspect {profile}.")
        return {"wall_s": elapsed, "action_s": actions}


if __name__ == "__main__":
    result = {"sasso": PIN, "runs": [measure() for _ in range(3)]}
    output = json.dumps(result, indent=2)
    print(output)
    (BUILD / "parser-profile.json").write_text(output + "\n")
