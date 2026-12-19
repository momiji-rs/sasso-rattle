"""Compare the optimizer with removing only Bulma's redundant @each in a temporary tree."""
import hashlib
import json
import os
import shutil
import subprocess as sp
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_time import PIN, batch
from frameworks import MODULES, PROJECTS
from tailguard_bench import BIN, BUILD, ROOT, arguments, compare, run


def remove_loop(path):
    text = path.read_text()
    header = "    @each $digits-fg, $fg-l in $shades {\n"
    needle = header + "      @if (map.has-key($combos, $digits-bg) == false) {"
    assert text.count(needle) == 1
    start = text.index(needle)
    end = text.index("\n    }\n", start)
    body = text[start + len(header):end]
    assert "$digits-fg" not in body and "$fg-l" not in body
    # Preserve line numbers and every character inside the conditional.
    path.write_text(text[:start] + "\n" + body + "\n" + text[end + len("\n    }"):])


def control(args, folder):
    os.sched_setaffinity(0, {args.cpu})
    package, version, entry = PROJECTS["bulma"]
    root = MODULES / package
    assert json.loads((root / "package.json").read_text())["version"] == version
    paths = {}
    for label in ("original", "unrolled"):
        shutil.copytree(root / "sass", folder / label / "sass")
        paths[label] = folder / label / entry
    remove_loop(paths["unrolled"].parent / "utilities/css-variables.scss")
    original, unrolled = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", *paths.values()]))
    assert original == unrolled
    modes = ("off", "stream")
    digests = {}
    for suffix, style, css in zip(("", "-c"), ("expanded", "compressed"), original, strict=True):
        reference = run(BIN, paths["original"], "off" + suffix)
        compare(paths["original"], "Dart Sass", css.encode(), reference[0])
        for label, path in paths.items():
            for mode in modes:
                out, log = run(BIN, path, mode + suffix)
                compare(path, mode, reference[0], out)
                # The warning frames contain each temporary tree's name.
                normalized = log.replace(f"/{label}/sass/".encode(), b"/original/sass/")
                compare(path, mode + " warnings", reference[1], normalized)
        digests[style] = hashlib.sha256(css.encode()).hexdigest()
    commands = [(label, mode) for label in paths for mode in modes]
    rows = {name: {m: [] for m in modes} for name in paths}
    for i in range(args.rounds):
        for name, mode in reversed(commands) if i % 2 else commands:
            sample = batch((BIN, mode), paths[name], 4, original[0].encode())
            rows[name][mode].append(sample["instructions"])
    result = dict(cpu=args.cpu, pin=PIN, bulma=version, rounds=args.rounds, iterations=4,
                  rustc=sp.check_output(["rustc", "-V"], text=True).strip(),
                  sha256=digests, instructions=rows)
    (BUILD / "tailguard-control.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    with TemporaryDirectory(dir=BUILD) as tmp:
        control(arguments(), Path(tmp))
