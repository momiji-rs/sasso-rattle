"""Count the tables examined by the two existing lexical read paths."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "binding-profile-src"
shutil.copytree(BUILD / "positions-src", dest, dirs_exist_ok=True)
for file, family, scope, condition in (
        ("eval/scope.rs", "lookup", "scope", "scope.borrow().get(name)"),
        ("eval/numeric.rs", "number", "frame", "frame.borrow().get(name.as_ref())")):
    loop = f"for {scope} in self.scopes.iter().rev() {{"
    replace(dest, file, loop, f"""crate::probe("{family}", "chain", self.scopes.len());
        for (depth, {scope}) in self.scopes.iter().rev().enumerate() {{
            crate::probe("{family}", "width", {scope}.borrow().len());""")
    anchor = f"if let Some(v) = {condition} {{"
    replace(dest, file, anchor, anchor + f"""
        crate::probe("{family}", if depth+1 == self.scopes.len() {{ "global" }} else {{ "local" }}, depth+1);""")
(dest / "framework.rs").touch()
