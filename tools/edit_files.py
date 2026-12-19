"""Edit actual transitive framework dependencies only in temporary copies."""
import hashlib
import os
from pathlib import Path
import shutil
import tempfile

from edit_bench import BUILD, MODULES, PROJECTS, REFERENCE, ROOT, SCALAR, compare, run, watch

CHANGES = {
    "bootstrap": ("_variables.scss", "#0d6efd", "#ac0102"),
    "bulma": ("utilities/initial-variables.scss", "hsl(233, 100%, 63%)", "hsl(159, 100%, 63%)"),
    "fontawesome": ("_variables.scss", ": fa !default;", ": fx !default;"),
}


def check(name, root):
    package, _, file = PROJECTS[name]
    rel = Path(file)
    # Copy the Sass tree only. The installed package stays untouched.
    shutil.copytree(MODULES / package / rel.parent, root / "vendor")
    source = root / "app.scss"
    source.write_text(f'@use "vendor/{rel.name}" as vendor;\n' + (ROOT / "incremental/app.scss").read_text())
    target, before, after = CHANGES[name]
    partial = root / "vendor" / target
    original = partial.read_bytes()
    changed = original.replace(before.encode(), after.encode(), 1)
    if original == changed or len(original) != len(changed):
        raise SystemExit(f"Unexpected {name} partial")
    old = partial.stat()
    for suffix in ("", "-c"):
        seen = []
        with watch(SCALAR, source, suffix) as update:
            for contents, hit in [(original, False), (original, True), (changed, False),
                                  (changed, True), (original, False)]:
                partial.write_bytes(contents)
                os.utime(partial, ns=(old.st_atime_ns, old.st_mtime_ns))
                expected = run(REFERENCE, source, "compile" + suffix)[0]
                compare(partial, "session", expected, update(source, hit))
                seen.append(hashlib.sha256(expected).digest())
        if not (seen[0] == seen[1] == seen[4] and seen[2] == seen[3] and seen[0] != seen[2]):
            raise SystemExit(f"Unobservable edit in {name}")
    print(f"Checked {name} dependency edit and revert in both styles.", flush=True)


if __name__ == "__main__":
    for package in PROJECTS:
        with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
            check(package, Path(tmp))
