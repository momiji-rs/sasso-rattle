"""Build the export catalog on the disposable experiment 09 compiler."""
import shutil

from prepare import BUILD, ROOT
from builtin_source import replace

if __name__ == "__main__":
    dest = BUILD / "modules-src"
    shutil.copytree(BUILD / "rules-src", dest, dirs_exist_ok=True)
    replace(dest, "ast.rs", "pub(crate) struct Callable {",
            "pub(crate) struct Callable {\n    pub snapshot_text: String,")
    replace(dest, "parser/at_rules.rs", "let callable = Rc::new(Callable {",
            """let callable = Rc::new(Callable {
            snapshot_text: if is_function { self.sc.slice_from(name_mark) } else { String::new() },""")
    for source, target in (("exports", "eval/memo.rs"), ("snapshot", "edit.rs")):
        with (dest / target).open("a") as f:
            f.write("\n" + (ROOT / "modules" / (source + ".rs")).read_text())
