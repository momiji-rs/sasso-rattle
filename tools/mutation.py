"""Check that a scanner which drops the percent flag fails its proof."""
from pathlib import Path
import os
import shutil
import subprocess as sp
import tempfile

from prepare import BUILD, ROOT

BUILD.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
    copy = Path(tmp) / "selector"
    shutil.copytree(ROOT / "selector", copy)
    source = copy / "src/lib.rt"
    code = source.read_text()
    if code.count("percent = true;") != 1:
        raise SystemExit("Update the mutation for this version of classify.")
    source.write_text(code.replace("percent = true;", "percent = false;"))
    target = f"//{copy.relative_to(ROOT)}:selector"
    run = sp.run([os.environ.get("BAZEL", "bazel"), "build", target],
                 cwd=ROOT, stdout=sp.PIPE, stderr=sp.STDOUT, text=True)
    (BUILD / "mutation.log").write_text(run.stdout)
    if not run.returncode or "error: `classify` has goals" not in run.stdout:
        raise SystemExit("Expected a failed classify proof. See build/mutation.log.")
    print("ok  the proof rejected a scanner that ignores '%'")
