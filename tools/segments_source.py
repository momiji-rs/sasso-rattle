"""Freeze either or both selector sequences after their Vec builders finish."""
import shutil
import sys
from builtin_source import BUILD, ROOT, replace

if sys.argv[1:] == ["--meter"]:
    from audit_source import generate
    generate("segments", True)
    sys.exit()

dest = BUILD / "segments-src"
shutil.copytree(BUILD / "tailguard-src", dest, dirs_exist_ok=True)
shutil.copy(ROOT / "segments/segment.rs", dest / "selector/segment.rs")
file = "selector/mod.rs"
replace(dest, file, "pub simples: Vec<Simple>,", "pub simples: segment::Atoms,")
replace(dest, file, "pub components: Vec<ComplexComponent>,", "pub components: segment::Parts,")
replace(dest, file, "const _: () = {\n    use std::mem::size_of;",
        "mod segment;\n#[cfg(not(segment_counts))]\nconst _: () = {\n    use std::mem::size_of;")
replace(dest, file, "base.compound.simples.clone()", "base.compound.simples.to_vec()")
replace(dest, file, "let components = d\n        .comps", "let components: Vec<_> = d\n        .comps")
replace(dest, file, "components: Vec::new(),", "components: Vec::new().into(),")
replace(dest, file, "simples: unified_base?,", "simples: unified_base?.into(),")
replace(dest, file, 'simples: vec![Simple::Placeholder("<temp>".to_string())],',
        'simples: vec![Simple::Placeholder("<temp>".to_string())].into(),')
for arg in ("a.to_vec()", "b.to_vec()", "rootish", "base"):
    replace(dest, file, "Compound { simples: " + arg + " }", "Compound { simples: " + arg + ".into() }")
for name, nc, ns, nu in ((file, 2, 3, 4), ("selector/parse.rs", 1, 1, 0)):
    path = dest / name
    s = path.read_text()
    for count, a, b in (
        (nc, "\n        components,\n", "\n        components: components.into(),\n"),
        (ns, "Compound { simples }", "Compound { simples: simples.into() }"),
        (nu, "Compound { simples: unified }", "Compound { simples: unified.into() }"),
    ):
        assert s.count(a) == count, (name, a, s.count(a))
        s = s.replace(a, b)
    path.write_text(s)
(dest / "framework.rs").touch()
