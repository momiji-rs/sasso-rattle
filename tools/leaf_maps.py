"""Check selector lists, grouping, extensions and errors with and without maps."""
from itertools import product
import json
from pathlib import Path
import re
import subprocess as sp
from tempfile import TemporaryDirectory

from segments_maps import capture, mapped
from leaf_bench import BIN, BUILD, FIXTURES, ROOT, STOCK, run, save


def matrix():
    cases = []
    for suffix, space, wrapper in product(("-1", "-x:hover", "-y, .also", "-茶"),
                                          ("", " ", "\t", "\n"), ("", ".parent", "@media print")):
        i = len(cases)
        rule = f'.#{{$a + $b + $c}}{space}{{ order: {i}; }}'
        if wrapper:
            rule = f"{wrapper} {{ {rule} }}"
        cases.append(f'$a: "item"; $b: "-{i}"; $c: "{suffix}"; {rule}')
    return "\n".join(cases), len(cases)


def invisible():
    path = ROOT / "leaf/invisible.scss"
    dart, = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", path]))
    result = {}
    for i, suffix in enumerate(("", "-c")):
        reference = run(STOCK, path, "compile" + suffix)
        for binary in BIN.values():
            assert run(binary, path, "stream" + suffix) == reference
        css = reference[0].decode()
        if i:
            assert css == dart[i]
        else:
            assert css != dart[i] and dart[i].count("\n\n") == 1
            assert css == dart[i].replace("\n\n", "\n")
        result[("expanded", "compressed")[i]] = dict(stock=css, dart=dart[i])
    return result


def check():
    names = [b.name.removesuffix("-run") for b in BIN.values()]
    drivers = [BUILD / f"{name}-maps" for name in names]
    fixtures = [ROOT / f"leaf/{name}.scss" for name in FIXTURES]
    with TemporaryDirectory(dir=BUILD) as tmp:
        path = Path(tmp) / "classes.scss"
        source, n = matrix()
        path.write_text(source)
        report = capture(Path(tmp), BIN, drivers, [*fixtures, path])
        report["classes"] = n
    report["invisible"] = invisible()
    for file in ("leaf/error.scss", "utility/error.scss"):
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
