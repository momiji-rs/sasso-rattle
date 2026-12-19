"""Add per-compilation unit handles to the combined experiment."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "storage-pool-src"
shutil.copytree(BUILD / "storage-combined-src", dest, dirs_exist_ok=True)
with (dest / "value.rs").open("a") as f:
    f.write((ROOT / "storage/pool.rs").read_text())
replace(dest, "value.rs", "Units::Single(Rc::new(Rc::from(unit)))", "Units::Single(dynamic_unit(unit))")
replace(dest, "value.rs", "Some(u) => Units::Single(Rc::new(u))", "Some(u) => Units::Single(dynamic_unit(&u))")
p = dest / "framework.rs"
s = p.read_text()
anchor = "let _canon_scope = importer::enter_compile_cache_scope();"
assert s.count(anchor) == 2
p.write_text(s.replace(anchor, anchor + "\n    let _units = value::UnitScope::enter();"))
