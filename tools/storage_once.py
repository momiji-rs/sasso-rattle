"""Remember failed literal classification, too, without growing Expr."""
import shutil

from builtin_source import BUILD, replace

dest = BUILD / "storage-once-src"
shutil.copytree(BUILD / "storage-freeze-src", dest, dirs_exist_ok=True)


def patch(old, new):
    replace(dest, "ast.rs", old, new)


patch("OnceCell<Box<crate::value::Value>>", "OnceCell<Box<Option<crate::value::Value>>>")
patch("self.saved.get().map(|v| (**v).clone())", "self.saved.get().and_then(|v| (**v).clone())")
patch("if len < 4 {", "if len < 4 || self.saved.get().is_some() {")
patch("""if constant {
            let _ = self.saved.set(Box::new(value.clone()));
        }""", """let value = constant.then(|| value.clone());
        let _ = self.saved.set(Box::new(value));""")
(dest / "framework.rs").touch()
