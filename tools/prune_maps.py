"""Check selector lists, grouping, extensions and errors with and without maps."""
from itertools import product
import json
from pathlib import Path
import re
import subprocess as sp
from tempfile import TemporaryDirectory

from segments_maps import capture, mapped
from prune_bench import BIN, BUILD, FIXTURES, ROOT, STOCK, run, save


def matrix():
    cases = []
    for width, sep, late in product(range(1, 5), (" ", " > ", " + "), (True, False)):
        i = len(cases)
        targets = [f".t-{i}-{j}" for j in range(width)]
        rules = [f".x-{i}-{j}, .y-{i}-{j} {{ @extend {target}; }}" for j, target in enumerate(targets)]
        source = sep.join(targets) + f" {{ order: {i}; }}"
        cases.append("\n".join([source, *rules] if late else [*rules, source]))
    return "\n".join(cases), len(cases)


def repeated():
    path = ROOT / "prune/breaks.scss"
    dart, = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", path]))
    result = {}
    for i, suffix in enumerate(("", "-c")):
        reference = run(STOCK, path, "compile" + suffix)
        for binary in BIN.values():
            assert run(binary, path, "stream" + suffix) == reference
        css = reference[0].decode()
        assert css != dart[i]
        result[("expanded", "compressed")[i]] = dict(stock=css, dart=dart[i])
    return result


def check():
    names = [b.name.removesuffix("-run") for b in BIN.values()]
    drivers = [BUILD / f"{name}-maps" for name in names]
    fixtures = [ROOT / f"prune/{name}.scss" for name in FIXTURES]
    with TemporaryDirectory(dir=BUILD) as tmp:
        path = Path(tmp) / "axes.scss"
        source, n = matrix()
        path.write_text(source)
        report = capture(Path(tmp), BIN, drivers, [*fixtures, path])
        report["axes"] = n
    report["repeated"] = repeated()
    for file in ("prune/error.scss", "leaf/error.scss"):
        failure = ROOT / file
        oracle = json.loads(sp.check_output(["node", ROOT / "lists/oracle.cjs", failure]))["errors"]
        results = {"mapped": mapped(failure, drivers)}
        for name in names:
            p = sp.run([BUILD / f"{name}-timed", "stream"], input=f"{failure}\n",
                       text=True, check=True, capture_output=True)
            results[name] = p.stdout.splitlines()
        for label, lines in results.items():
            errors = []
            for line in lines:
                match = re.match(r'^Err\(Error \{ message: (".*?"), line: (\d+), col: (\d+),', line)
                assert match, line
                errors.append([json.loads(match[1]), int(match[2]), int(match[3])])
            assert errors == oracle, (file, label, errors, oracle)
            results[label] = errors
        report[file] = dict(dart=oracle, observed=results)
    save("maps", report)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    check()
