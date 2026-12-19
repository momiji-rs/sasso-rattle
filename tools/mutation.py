"""Require specific proof failures in disposable copies of the libraries."""
from pathlib import Path
import os
import shutil
import subprocess as sp
import tempfile

from prepare import BUILD, ROOT


def reject(crate, original, broken, diagnostic):
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        copy = Path(tmp) / crate
        shutil.copytree(ROOT / crate, copy)
        source = copy / "src/lib.rt"
        code = source.read_text()
        if code.count(original) != 1:
            raise SystemExit(f"Update the {crate} mutation for this version.")
        source.write_text(code.replace(original, broken))
        target = f"//{copy.relative_to(ROOT)}:{crate}"
        run = sp.run([os.environ.get("BAZEL", "bazel"), "build", target],
                     cwd=ROOT, stdout=sp.PIPE, stderr=sp.STDOUT, text=True)
        log = BUILD / f"{crate}-mutation.log"
        log.write_text(run.stdout)
        if not run.returncode or diagnostic not in run.stdout:
            raise SystemExit(f"Expected a failed {crate} proof. See {log}.")
        print(f"ok  {crate} rejected {original!r} -> {broken!r}")


BUILD.mkdir(exist_ok=True)
reject("selector", "percent = true;", "percent = false;", "error: `classify` has goals")
reject("rounding", ">= b'5'", "> b'5'", "`way.element-fraction.value` = `53`")
reject("cursor", "add(1), 1)", "add(1), 0)", "error: `advance` has goals")
