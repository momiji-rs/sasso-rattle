"""Remove unproductive extension work and stream the component product."""
import shutil
from builtin_source import BUILD, ROOT

dest = BUILD / "prune-src"
shutil.copytree(BUILD / "leaf-src", dest, dirs_exist_ok=True)
path = dest / "selector/mod.rs"
s = path.read_text()
# Generate the same weave algorithm over references to the selected options.
a = s.index("fn weave(complexes: &[DComplex])")
b = s.index("\n}", a) + 2
weave = s[a:b].replace("fn weave(complexes: &[DComplex])", "fn weave_path(complexes: &[&DComplex])")
weave = weave.replace("return complexes.to_vec();", "return complexes.iter().copied().cloned().collect();")
weave = weave.replace("for complex in &complexes[1..]", "for &complex in &complexes[1..]")
(dest / "selector/prune.rs").write_text((ROOT / "prune/paths.rs").read_text() + "\n" + weave + "\n")
s += "\nmod prune;\n"
a = s.index("    let d = to_dart(complex);", s.index("fn extend_complex_breaks("))
s = s[:a] + """    #[cfg(prune_counts)]
    crate::probe("complex", "attempt", 0);
    if complex.components.iter().all(|p| prune::inert(&p.compound, extensions)) {
        #[cfg(prune_counts)]
        crate::probe("complex", "miss", 0);
        return vec![(complex.clone(), in_break, in_orig)];
    }
    if cfg!(prune_bare) {
        if let Some(out) = prune::bare(complex, in_break, in_orig, orig_scope, extensions, ext_breaks) {
            return out;
        }
    }
""" + s[a:]
a = s.index("    let effective = expand_pseudos_in_compound", s.index("fn extend_component("))
s = s[:a] + """    #[cfg(prune_counts)]
    crate::probe("part", "attempt", 0);
    if prune::inert(&comp.compound, extensions) {
        #[cfg(prune_counts)]
        crate::probe("part", "miss", 0);
        return None;
    }
""" + s[a:]
# Keep one copy of identity, deduplication and line-break handling.
a = s.index("    let mut combos:", s.index("fn extend_complex_breaks("))
b = s.index("    // dart's fast path", a)
c = s.index("    for (path, pflag) in combos {", b)
d = s.index("            let c = from_dart(&woven);", c)
e = s.index("\n        }\n    }\n    out\n}", d)
consume = s[d:e].replace("from_dart(&woven)", "from_dart(woven)")
consume = consume.replace("            let c =", """            #[cfg(prune_counts)]
            crate::probe("weave", "candidate", 0);
            let c =""").replace("                out.push", """                #[cfg(prune_counts)]
                crate::probe("weave", "kept", 0);
                out.push""")
s = s[:a] + s[b:c] + """    let mut consume = |woven: &DComplex, pflag: bool| {
""" + consume + """
    };
    if cfg!(prune_stream) {
        prune::visit(&per_component, consume);
    } else {
""" + s[a:b] + s[c:d] + """            consume(&woven, pflag);
        }
    }
""" + s[e + len("\n        }"):]
a = s.index("        for d in build_extended_compound(comp, simples, &refs) {", s.index("fn extend_component("))
s = s[:a] + """        #[cfg(prune_counts)]
        crate::probe("unify", "attempt", 0);
        let products = build_extended_compound(comp, simples, &refs);
        #[cfg(prune_counts)]
        if products.is_empty() { crate::probe("unify", "empty", 0); }
        for d in products {
""" + s[a:].split("\n", 1)[1]
path.write_text(s)
(dest / "framework.rs").touch()
