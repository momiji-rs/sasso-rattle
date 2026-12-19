"""Measure the same invalidation policy with a much larger application tail."""
import json
import os
from pathlib import Path
import subprocess as sp

from edit_bench import WORK, ROOT, SCALAR, REFERENCE, run, compare, arguments, measure, inputs, watch


def prepare(confirm):
    header = inputs()["bulma"].read_text().splitlines()[0]
    paths = {}
    sizes = (40, 400, 4000, 10000) if confirm else (40, 400, 4000)
    for n in sizes:
        name = f"bulma_{n}"
        path = WORK / (name + ".scss")
        edited = Path(str(path) + ".edit")
        source = header + "\n$unit: 3px;\n" + "".join(
            f".c{i} {{ padding: $unit * {i % 9 + 1}; opacity: 0.75; }}\n" for i in range(n))
        path.write_text(source)
        edited.write_text(source.replace("3px", "5px"))
        paths[name] = path
    return paths


if __name__ == "__main__":
    args = arguments()
    confirm = os.getenv("EDIT_CONFIRM") == "1"
    paths = prepare(confirm)
    files = [p for path in paths.values() for p in (path, Path(str(path) + ".edit"))]
    dart = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", *files]))
    for i, path in enumerate(paths.values()):
        for j, suffix in enumerate(("", "-c")):
            with watch(SCALAR, path, suffix) as update:
                for n in range(3):
                    ix = 2 * i + n % 2
                    src = files[ix]
                    css = run(REFERENCE, src, "compile" + suffix)[0]
                    compare(src, "Dart Sass", dart[ix][j].encode(), css)
                    compare(src, "session", css, update(src, n > 0))
    print(f"Checked both styles for {len(paths)} sizes.", flush=True)
    if args.bench:
        cases = (("edit", k, (SCALAR, "full"), (SCALAR, "warm")) for k in paths)
        measure(args, paths, cases, "edit-scale-confirm.json" if confirm else "edit-scale.json")
