"""Count repeated coverage tests within individual trim calls, outside timing builds."""
import shutil
import sys

from builtin_source import replace
from profile46 import BUILD, VERSIONS, inputs, save
from segments_bench import observation


def instrument():
    dest = BUILD / "profile46-trim-src"
    shutil.copytree(BUILD / "prune-src", dest, dirs_exist_ok=True)
    file = "selector/mod.rs"
    anchor = "    // dart `_sourceSpecificityFor`: a compound's source specificity is the"
    replace(dest, file, anchor, """    let mut checked = FxHashSet::default();
    crate::probe("trim", "lists", selectors.len());
""" + anchor)
    replace(dest, file, "                if result[j].0 == *c1 {",
            """                crate::probe("trim", "original_eq", 0);
                if result[j].0 == *c1 {
                    crate::probe("trim", "original_drop", 0);""")
    anchor = "        let covers = |c2: &Complex| complex_specificity(c2) >= max_spec && complex_is_superselector(c2, c1);"
    replace(dest, file, anchor, """        let mut covers = |c2: &Complex| {
            crate::probe("trim", "specificity", 0);
            if checked.insert(c2.clone()) {
                crate::probe("trim", "distinct", 0);
            }
            if complex_specificity(c2) < max_spec {
                return false;
            }
            crate::probe("trim", "coverage", 0);
            if complex_is_superselector(c2, c1) {
                crate::probe("trim", "covered", 0);
                return true;
            }
            false
        };""")
    (dest / "framework.rs").touch()


def check():
    from audit_inputs import CASES, run
    files = inputs()
    binary, mode = VERSIONS["after"]
    cases = {}
    for name in (*CASES, "matrix", "chains", "weave", "extend_guards", "prune_product", "prune_flags"):
        path = files[name]
        cases[name] = {}
        for suffix, style in (("", "expanded"), ("-c", "compressed")):
            ref = run(binary, path, mode + suffix)
            lines = observation(BUILD / "profile46-trim", path, mode + suffix, ref, b"probe ")
            hist = {k: int(n) for _, n, k in (s.decode().split() for s in lines)}
            cases[name][style] = hist
        assert cases[name]["expanded"] == cases[name]["compressed"]
        print(name, {k: n for k, n in hist.items() if not k.startswith("trim.lists/")})
    save("trim", cases)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    if sys.argv[1:] == ["--instrument"]:
        instrument()
    else:
        check()
