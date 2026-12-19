"""Explain direct inserts that could not reuse the original local map."""
import json
import shutil
import sys

from builtin_source import replace
from callcost_bench import BUILD, BIN, count, inputs, run, save


def instrument():
    dest = BUILD / "callcost-owners-src"
    shutil.copytree(BUILD / "callcost-callcost-phase-src", dest, dirs_exist_ok=True)
    anchor = 'crate::probe("moved", "wrapper:map:set", 0);'
    replace(dest, "eval/meta.rs", anchor, anchor + """
        let reason = if target.is_none() {
            "no_target"
        } else if Rc::strong_count(&map.entries) != 2 {
            "strong_count"
        } else if Rc::weak_count(&map.entries) != 0 {
            "weak_handle"
        } else {
            "binding"
        };
        crate::probe(reason, "wrapper:map:set", 0);""")
    (dest / "framework.rs").touch()


def check():
    files = inputs()
    results = {}
    cases = json.loads((BUILD / "callcost-counts.json").read_text())["cases"]
    for name in ("bulma", "aliases", "grow"):
        for style, mode in (("expanded", "stream"), ("compressed", "stream-c")):
            path = files[name]
            row = count("owners", path, mode, run(BIN["cold"], path, mode))
            wrapper = row["operations"]["wrapper:map:set"]
            reasons = {k: wrapper.pop(k, 0) for k in ("no_target", "strong_count", "weak_handle", "binding")}
            assert sum(reasons.values()) == wrapper.get("moved", 0)
            ref = cases[name][style]["reuse"]
            assert all(ref[k] == v for k, v in row.items())
            results.setdefault(name, {})[style] = reasons
            print(name, style, reasons)
    save("owners", results)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    if sys.argv[1:] == ["--instrument"]:
        instrument()
    else:
        check()
