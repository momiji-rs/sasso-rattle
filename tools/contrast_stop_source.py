"""Separate control to isolate the cost of retrying a failed plan."""
import shutil
from builtin_source import BUILD, replace

dest = BUILD / "contrast-stop-src"
shutil.copytree(BUILD / "contrast-src", dest, dirs_exist_ok=True)
for old, new in (
    ('"pair" | "all" => 2,', '"pair" | "all" => 2, "stop" => 3,'),
    ("    setup: &'a [Stmt],", "    pub(super) active: bool,\n    setup: &'a [Stmt],"),
    ("let plan = Self {", "let plan = Self { active: true,"),
    ("gate: if mode == 2", "gate: if mode >= 2"),
    ("pub(super) fn run(\n        &self,", "pub(super) fn run(\n        &mut self,"),
    ('note("fallback");', 'note("fallback");\n            self.active = MODE.get() != 3;'),
):
    replace(dest, "eval/contrast.rs", old, new)
replace(dest, "eval/mod.rs", "let plan = contrast::Plan::prepare", "let mut plan = contrast::Plan::prepare")
replace(dest, "eval/mod.rs", """match &plan {
                            Some(p) => p.run(self, parents, sink),
                            None => self.exec(&e.body, parents, sink),""",
        """match &mut plan {
                            Some(p) if p.active => p.run(self, parents, sink),
                            _ => self.exec(&e.body, parents, sink),""")
