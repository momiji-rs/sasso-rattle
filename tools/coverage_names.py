"""Add borrowing of pseudo names to the borrowed component variant."""
import shutil
from builtin_source import BUILD, ROOT

dest = BUILD / "coverage-names-src"
shutil.copytree(BUILD / "coverage-src", dest, dirs_exist_ok=True)
path = dest / "selector/mod.rs"
s = path.read_text()
a = s.index("    let base = name.split", s.index("fn is_pseudo_element("))
b = s.index("\n}", a)
s = s[:a] + "    names::legacy(name)" + s[b:]
a = s.index("fn pseudo_specificity(")
b = s.index("\n}", a) + 2
old = s[a:b].replace("fn pseudo_specificity(", "fn reference_specificity(")
s = s[:a] + """fn pseudo_specificity(text: &str) -> u64 {
    names::specificity(text)
}

#[cfg(test)]
""" + old + s[b:] + "\nmod names;\n"
path.write_text(s)
shutil.copyfile(ROOT / "coverage/names.rs", dest / "selector/names.rs")
(dest / "framework.rs").touch()
