"""Build the candidate engines only in disposable copies of the pinned Rust sources."""
import shutil
import subprocess as sp

from prepare import BUILD, ROOT

if __name__ == "__main__":
    for variant in ("index", "fold"):
        dest = BUILD / f"{variant}-src"
        shutil.copytree(BUILD / "eval-upstream/src", dest, dirs_exist_ok=True)
        if variant == "index":
            sp.run(["patch", "-s", "-p1", "-i", ROOT / "runtime/map-index.patch"], cwd=dest, check=True)
        else:
            shutil.copyfile(ROOT / "runtime/reduction.rs", dest / "eval/reduction.rs")
            entry = dest / "eval/mod.rs"
            entry.write_text(entry.read_text().replace("mod control_flow;", "mod control_flow;\nmod reduction;"))
            calls = dest / "eval/control_flow.rs"
            old = "let r = self.run_fn_body(&func.def.body);"
            text = calls.read_text()
            assert text.count(old) == 1
            calls.write_text(text.replace(old, """let r = match super::reduction::try_fold(self, &func.def.body) {
                    Some(value) => Ok(Some(value)),
                    None => self.run_fn_body(&func.def.body),
                };"""))
