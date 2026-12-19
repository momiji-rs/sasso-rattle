"""Count fast-path hits in separate untimed builds on the same inputs."""
import json
import os
import shutil
import subprocess as sp
import tempfile
from pathlib import Path

from frameworks import PROJECTS, MODULES, STOCK
from runtime import BUILD, ROOT, compare, inputs, output

COUNTERS = """
use std::sync::atomic::{AtomicUsize, Ordering};
static PROBES: AtomicUsize = AtomicUsize::new(0);
static HITS: AtomicUsize = AtomicUsize::new(0);
fn count(counter: &AtomicUsize) { counter.fetch_add(1, Ordering::Relaxed); }
"""


def instrument(engine, tmp):
    src = Path(tmp) / engine
    shutil.copytree(BUILD / (engine + "-src"), src)

    def before(path, marker, code):
        file = src / path
        text = file.read_text()
        assert text.count(marker) == 1
        file.write_text(text.replace(marker, code + marker))

    if engine == "index":
        before("value.rs", "if let Value::Str(s) = key {\n            if self.len() >= 64",
               "crate::count(&crate::PROBES);\n        ")
        before("value.rs", "let index = self.strings.get_or_init", "crate::count(&crate::HITS); ")
    else:
        before("eval/control_flow.rs", "let r = match super::reduction::try_fold",
               "crate::count(&crate::PROBES); ")
        before("eval/reduction.rs", "Some(Value::Number(Number::unitless(acc", "crate::count(&crate::HITS); ")
    driver = (ROOT / "runtime/framework.rs").read_text().replace(
        'print!("{}", css);',
        'print!("{}", css); eprintln!("counts {} {}", PROBES.load(Ordering::Relaxed), HITS.load(Ordering::Relaxed));')
    (src / "instrument.rs").write_text((src / "lib.rs").read_text() + COUNTERS + driver)
    binary = Path(tmp) / (engine + "-counts")
    sp.run([os.getenv("RUSTC", "rustc"), "--edition=2021", "-Copt-level=1", "-Cpanic=abort",
            src / "instrument.rs", "-o", binary], check=True,
           env=dict(os.environ, CARGO_PKG_VERSION="0.23.3", CARGO_MANIFEST_DIR=str(BUILD / "eval-upstream")))
    return binary


if __name__ == "__main__":
    files = {name: MODULES / pkg / entry for name, (pkg, _, entry) in PROJECTS.items()}
    files.update(scope=ROOT / "evalbench/cases/scope.scss", large=BUILD / "eval-inputs/generated/large.scss",
                 get_8192=inputs()["get_8192"])
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        stats = {}
        for engine in ("index", "fold"):
            binary = instrument(engine, tmp)
            stats[engine] = {}
            for name, path in files.items():
                run = sp.run([binary, "compile", path, "0"], capture_output=True)
                if run.returncode:
                    raise SystemExit(run.stderr[-1000:])
                _, css = run.stdout.split(b"\n", 1)
                compare(path, engine, output(STOCK, "compile", path), css)
                label, attempts, hits = run.stderr.splitlines()[-1].split()
                assert label == b"counts"
                stats[engine][name] = {"attempts": int(attempts), "hits": int(hits)}
                print(engine, name, stats[engine][name], flush=True)
        (BUILD / "coverage.json").write_text(json.dumps(stats, indent=2) + "\n")
