"""Allow weak handles during map updates and maintain the evaluator's position cache."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "writeidx-src"
shutil.copytree(BUILD / "callcost-src", dest, dirs_exist_ok=True)
replace(dest, "eval/meta.rs", " == 2 && Rc::weak_count(&map.entries) == 0 {", " == 2 {")
replace(dest, "eval/meta.rs", "local.insert(key, value);", """#[cfg(write_index)]
                            self.insert_local(local, key, value);
                            #[cfg(not(write_index))]
                            local.insert(key, value);""")
with (dest / "eval/positions.rs").open("a") as out:
    out.write("\n" + (ROOT / "writeidx/insert.rs").read_text())
(dest / "framework.rs").touch()
