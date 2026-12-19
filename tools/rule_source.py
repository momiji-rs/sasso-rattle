"""Install the rule session beside an unchanged experiment 07 hybrid evaluator."""
import shutil

from prepare import BUILD, ROOT
from builtin_source import replace

if __name__ == "__main__":
    dest = BUILD / "rules-src"
    shutil.copytree(BUILD / "edit-hybrid-src", dest, dirs_exist_ok=True)
    shared, marker, _ = (ROOT / "incremental/edit.rs").read_text().partition("// Allow local Sass expressions")
    assert marker
    (dest / "edit.rs").write_text(shared + (ROOT / "rules/plan.rs").read_text()
                                  + (ROOT / "rules/session.rs").read_text())
    shutil.copyfile(ROOT / "rules/driver.rs", dest / "driver.rs")
    for method in ("lookup", "set_local"):
        replace(dest, "eval/scope.rs", f"pub(super) fn {method}(", f"pub(crate) fn {method}(")
