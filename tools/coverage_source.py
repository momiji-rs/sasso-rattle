"""Project leading and trailing combinators onto one borrowed comparison."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "coverage-src"
shutil.copytree(BUILD / "prune-src", dest, dirs_exist_ok=True)
file = "selector/mod.rs"
path = dest / file
s = path.read_text()
a = s.index("    let d1 = to_dart(c1);", s.index("fn complex_is_superselector("))
b = s.index("/// Whether `combinator1`", a)
# In test builds keep the old matcher as a differential oracle.
old = s[a:b].replace("complex_is_superselector_trailing(", "reference_trailing(")
s = s[:a] + """    coverage::covers(c1, c2)
}

mod coverage;
use coverage::trailing as complex_is_superselector_trailing;

#[cfg(test)]
mod reference {
    use super::*;
    pub(super) fn covers(c1: &Complex, c2: &Complex) -> bool {
""" + old + "}\n\n" + s[b:]
path.write_text(s)
replace(dest, file, "branches: &[Complex], b: &Compound, parents: &[TComp]) -> bool {",
        "branches: &[Complex], b: &Compound, parents: &impl Fn() -> Vec<TComp>) -> bool {")
replace(dest, file, "let mut target: Vec<TComp> = parents.to_vec();", "let mut target = parents();")
signature = "fn compound_is_superselector(a: &Compound, b: &Compound, parents: &[TComp]) -> bool {"
replace(dest, file, signature, signature + """
    compound_with_parents(a, b, || parents.to_vec())
}

fn compound_with_parents(a: &Compound, b: &Compound, parents: impl Fn() -> Vec<TComp>) -> bool {""")
replace(dest, file, "selector_pseudo_is_super(&name, &branches, b, parents)",
        "selector_pseudo_is_super(&name, &branches, b, &parents)")
shutil.copyfile(ROOT / "coverage/compare.rs", dest / "selector/coverage.rs")
(dest / "framework.rs").touch()
