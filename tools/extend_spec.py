"""Compare all switches on the pinned SCSS cases mentioning @extend."""
import json
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

from extend_bench import MODES as BASIC_MODES
from prepare import BUILD, PIN, SASSO

SPEC = BUILD / "ext-suite/spec"
MODES = (*BASIC_MODES, "direct")


def suite(*, all_scss=False):
    SPEC.mkdir(exist_ok=True, parents=True)
    for name in ("run_spec.py", "fetch.sh", "SPEC_VERSION.txt"):
        (SPEC / name).write_bytes(sp.check_output(["git", "-C", SASSO, "show", f"{PIN}:spec/{name}"]))
    pin = next(s.split()[1] for s in (SPEC / "SPEC_VERSION.txt").read_text().splitlines()
               if s.startswith("commit:"))
    root = SPEC / "sass-spec"
    if not root.exists():
        sp.run(["bash", "spec/fetch.sh"], cwd=SPEC.parent, check=True)
    if sp.check_output(["git", "-C", root, "rev-parse", "HEAD"], text=True).strip() != pin:
        raise ValueError("Unexpected sass-spec commit")
    sys.path.insert(0, str(SPEC))
    from run_spec import iter_all_cases
    cases = [c for c in iter_all_cases(root / "spec", root / "spec")
             if c.input_name == "input.scss" and c.input_bytes is None
             and (all_scss or any("@extend" in s for s in (c.input_text, *c.extra_files.values())))]
    return pin, cases


def check(tmp, cases, engines=None, on_diff=None):
    if engines is None:
        engines = {mode: (BUILD / "extend-spec", mode) for mode in MODES}
    paths = []
    for i, case in enumerate(cases):
        base = tmp / str(i)
        base.mkdir()
        for rel, text in case.extra_files.items():
            p = base / rel
            if not p.resolve().is_relative_to(base):
                raise ValueError(rel)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(case.extra_file_bytes.get(rel, text.encode()))
        path = base / case.input_name
        path.write_text(case.input_text)
        paths.append(str(path))
    data = ("\n".join(paths) + "\n").encode()

    def run(mode):
        proc = sp.run(engines[mode], input=data, capture_output=True)
        if proc.returncode:
            raise RuntimeError(proc.stderr[-1024:])
        lines = proc.stdout.splitlines()
        if len(lines) != 2 * len(paths):
            raise ValueError(len(lines))
        return lines, proc.stderr

    expected, diagnostics = run("base")
    for mode in engines:
        if mode == "base":
            continue
        actual, log = run(mode)
        for j, (a, b) in enumerate(zip(expected, actual, strict=True)):
            if a != b:
                if on_diff is None:
                    raise ValueError((mode, cases[j // 2].name, j % 2, a[:500], b[:500]))
                on_diff(mode, cases[j // 2].name, j % 2, a, b)
        if diagnostics != log:
            raise ValueError(f"{mode} stderr differs")
    return {style: dict(ok=sum(s.startswith(b"Ok(") for s in expected[i::2]),
                        error=sum(s.startswith(b"Err(") for s in expected[i::2]))
            for i, style in enumerate(("expanded", "compressed"))}


if __name__ == "__main__":
    pin, cases = suite()
    if not cases:
        raise ValueError("Empty suite")
    with TemporaryDirectory(dir=BUILD) as tmp:
        report = dict(pin=pin, cases=len(cases), modes=MODES, matched=check(Path(tmp), cases))
    print(report)
    (BUILD / "extend-spec.json").write_text(json.dumps(report, indent=2) + "\n")
