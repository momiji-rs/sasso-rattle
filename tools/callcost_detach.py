"""Untimed sensitivity check for allowing weak handles on private local maps."""
import json
import shutil
import sys

from builtin_source import replace
from segments_bench import observation
from callcost_bench import BUILD, BIN, ROOT, STOCK, compare, count, inputs, run, save, verify


def instrument():
    dest = BUILD / "callcost-detach-src"
    shutil.copytree(BUILD / "callcost-callcost-phase-src", dest, dirs_exist_ok=True)
    # The existing insert already uses Rc::make_mut. With one strong owner
    # it can move the vector and detach outstanding weak handles.
    replace(dest, "eval/meta.rs", " == 2 && Rc::weak_count(&map.entries) == 0 {", " == 2 {")
    (dest / "framework.rs").touch()


def check():
    files = inputs()
    extra = {"lookups": ROOT / "callcost/lookups.scss"}
    files.update(extra)
    verify(files, {})
    results = {}
    cases = json.loads((BUILD / "callcost-counts.json").read_text())["cases"]
    for name, path in files.items():
        for style, suffix in (("expanded", ""), ("compressed", "-c")):
            mode = "stream" + suffix
            reference = run(STOCK, path, "compile" + suffix)
            if name not in ("bulma", "aliases", "grow", "lookups"):
                observation(BUILD / "callcost-detach-probe", path, mode, reference, b"probe ")
                continue
            if name in cases:
                before = cases[name][style]["reuse"]
            else:
                for label, binary in BIN.items():
                    css, log = run(binary, path, mode)
                    compare(path, label, reference[0], css)
                    compare(path, label + " stderr", reference[1], log)
                before = count("reuse", path, mode, reference)
            after = count("detach", path, mode, reference)
            pair = {}
            for label, row in (("reuse", before), ("detach", after)):
                pair[label] = dict(wrapper=row["operations"]["wrapper:map:set"],
                                   builtins=row["phases"].get("builtins", {}))
            results.setdefault(name, {})[style] = pair
            print(name, style, pair)
    save("detach", dict(inputs=len(files), cases=results))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    if sys.argv[1:] == ["--instrument"]:
        instrument()
    else:
        check()
