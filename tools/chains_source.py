"""Combine indexed local maps with borrowed helper arguments and test caller slot reuse."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "chains-src"
shutil.copytree(BUILD / "writeidx-src", dest, dirs_exist_ok=True)
# The two experiments patch disjoint compiler modules. Verify this remains true.
for name in ("plans", "output", "templates"):
    file = f"eval/{name}.rs"
    if (dest / file).read_bytes() != (BUILD / "reads-src" / file).read_bytes():
        raise ValueError(f"Conflicting changes to {file}")
    shutil.copyfile(BUILD / "passargs-src" / file, dest / file)

file = "eval/scope.rs"
for anchor, replacement in (
    ("pub(super) struct SavedCallerEnv {", "    #[cfg(resume_slots)]\n    generation: u32,"),
    ("        let saved = SavedCallerEnv {", "            #[cfg(resume_slots)]\n            generation,"),
):
    replace(dest, file, anchor, anchor + "\n" + replacement)
anchor = "        slots::switch_chain();\n        let file = self.enter_origin_file(Some(&c.origin));"
replace(dest, file, anchor, """        #[cfg(resume_slots)]
        let generation = slots::suspend();
        #[cfg(not(resume_slots))]
""" + anchor)
anchor = "        slots::switch_chain();\n        self.pop_scope();"
replace(dest, file, anchor, """        #[cfg(resume_slots)]
        slots::resume(saved.generation);
        #[cfg(not(resume_slots))]
""" + anchor)

file = "eval/slots.rs"
anchor = "pub(super) fn switch_chain() {"
replace(dest, file, anchor, anchor + """
    #[cfg(resume_slots)]
    if ISSUED.get() < LIMIT {
        let fresh = ISSUED.get() + 1;
        ISSUED.set(fresh);
        GENERATION.set(fresh);
        return;
    }""")
with (dest / file).open("a") as out:
    out.write("\n" + (ROOT / "chains/epoch.rs").read_text())
(dest / "framework.rs").touch()
