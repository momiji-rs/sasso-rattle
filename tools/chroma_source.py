"""Add an independently guarded cache after existing fast paths."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "chroma-src"
shutil.copytree(BUILD / "units-src", dest, dirs_exist_ok=True)
shutil.copy(ROOT / "chroma/guard.rs", dest / "eval/chroma.rs")
replace(dest, "eval/memo.rs", "fn lookup(f:", "pub(super) fn lookup(f:")
replace(dest, "eval/mod.rs", "mod memo;", "mod memo;\nmod chroma;")
for file, field in (("mod.rs", "memo::Memo"), ("scope.rs", "Default::default()")):
    anchor = f"memo: {field},"
    replace(dest, "eval/" + file, anchor, anchor + "\n    chroma: " + field.replace("memo::Memo", "chroma::Slot") + ",")
file = "eval/control_flow.rs"
anchor = "        let mut clean = false;"
replace(dest, file, anchor, """        let chroma = super::chroma::lookup(self, func, &evaled);
        if let super::chroma::Lookup::Hit(n) = chroma {
            return Ok(Value::Number(n));
        }
""" + anchor)
anchor = "                path.finish(func, clean, &v);"
replace(dest, file, anchor, anchor + "\n                chroma.finish(func, &v);")
(dest / "framework.rs").touch()
