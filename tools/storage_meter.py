"""Add exclusive allocation counters to a separate copy of a storage driver."""
import shutil
import sys
from builtin_source import BUILD, ROOT, replace

name = sys.argv[1]
dest = BUILD / f"storage-{name}-meter-src"
shutil.copytree(BUILD / (name + "-src"), dest, dirs_exist_ok=True)


def prefix(file, anchor, extra):
    replace(dest, file, anchor, anchor + "\n" + extra)


prefix("arena.rs", "unsafe fn alloc(&self, layout: Layout) -> *mut u8 {",
       "crate::record(1, 1); crate::record(2, layout.size());")
prefix("arena.rs", "unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, new_size: usize) -> *mut u8 {",
       "crate::record(3, 1);")
prefix("arena.rs", "let new_ptr = self.alloc(new_layout);",
       "crate::record(4, layout.size().min(new_size));")
replace(dest, "value.rs", "#[derive(Debug, Clone, PartialEq)]\npub(crate) enum Value",
        "#[derive(Debug, PartialEq)]\npub(crate) enum Value")
with (dest / "value.rs").open("a") as f:
    census = (ROOT / "values/census.rs").read_text()
    f.write(census.replace('crate::probe("clone", self.type_name(), 0);', 'let _area=crate::Area::enter(3);'))
for file, method, area in [("parser/mod.rs", "parse_inner", 2), ("eval/modules.rs", "apply_extends", 4),
                           ("emit.rs", "emit", 5), ("value.rs", "insert", 6)]:
    text = (dest / file).read_text()
    marker = "fn " + method + "("
    assert text.count(marker) == 1
    pos = text.index("{", text.index(marker))
    prefix(file, text[text.index(marker):pos+1], f"let _area=crate::Area::enter({area});")
replace(dest, "framework.rs", "let css = run();",
        "let css = { let _area = Area::enter(1); run() }; measure_storage();")
with (dest / "framework.rs").open("a") as f:
    f.write((ROOT / "storage/meter.rs").read_text())
