"""Observe rejection sites in the unchanged experiment 44 algorithm."""
import shutil
from builtin_source import BUILD

dest = BUILD / "prune-observer-src"
shutil.copytree(BUILD / "leaf-src", dest, dirs_exist_ok=True)
path = dest / "selector/mod.rs"
s = path.read_text()


def insert(function, anchor, code):
    global s
    a = s.index("fn " + function + "(")
    b = s.index("\n}", a)
    assert s[a:b].count(anchor) == 1
    i = s.index(anchor, a)
    s = s[:i] + code + s[i:]


insert("trim_breaks", "    if selectors.len() > 100 {", """    crate::probe("trim", "input", selectors.len());
    if selectors.len() > 100 { crate::probe("trim", "bypass", selectors.len()); }
""")
insert("trim_breaks", "\n    result", '\n    crate::probe("trim", "output", result.len());')
insert("extend_complex_breaks", "    let d = to_dart(complex);",
       '    crate::probe("complex", "attempt", 0);\n')
insert("extend_complex_breaks", "    for (path, pflag) in combos {",
       '    crate::probe("paths", "product", combos.len());\n')
insert("extend_complex_breaks", "            let c = from_dart(&woven);",
       '            crate::probe("weave", "candidate", 0);\n')
insert("extend_complex_breaks", "                out.push((c, in_break || pflag, orig));",
       '                crate::probe("weave", "kept", 0);\n')
insert("extend_component", "    let effective = expand_pseudos_in_compound",
       '    crate::probe("part", "attempt", 0);\n')
insert("extend_component", "        for d in build_extended_compound(comp, simples, &refs) {",
       '        crate::probe("unify", "attempt", 0);\n')
path.write_text(s)
(dest / "framework.rs").touch()
