"""Prepare three builds with the same edit driver in disposable trees."""
import shutil

from builtin_source import SOURCE, BUILD, ROOT, direct, memo, install_registers, replace


def prepare():
    for name in ("stock", "hybrid", "scalar"):
        dest = BUILD / f"edit-{name}-src"
        if name == "stock":
            shutil.copytree(SOURCE, dest, dirs_exist_ok=True)
        elif name == "hybrid":
            install_registers(SOURCE, dest, "")
            direct(dest)
            memo(dest)
        else:
            shutil.copytree(BUILD / "edit-hybrid-src", dest, dirs_exist_ok=True)
            file = dest / "eval/memo.rs"
            head, sep, _ = file.read_text().partition("pub(super) fn prepare<'a>")
            assert sep
            head = head.replace("Key", "ColorKey").replace("HashMap<ColorKey, Number>", "HashMap<Vec<Scalar>, Value>")
            file.write_text(head + (ROOT / "incremental/scalars.rs").read_text())
            replace(dest, "eval/control_flow.rs", 'crate::probe("hit", &func.def.name, 1);',
                    'crate::probe("hit", &func.def.name, evaled.0.len());')
        if name != "scalar":
            for path, start in (("builtins/math.rs", "fn next_random() -> f64 {"),
                                ("builtins/string.rs", "fn fn_unique_id() -> Value {")):
                replace(dest, path, start, start + "\n    crate::edit::volatile();")
        for part in ("edit.rs", "driver.rs"):
            shutil.copyfile(ROOT / "incremental" / part, dest / part)
        main = (dest / "lib.rs").read_text() + '\nmod edit;\ninclude!("driver.rs");\n'
        (dest / "bench.rs").write_text(main)
        if name == "scalar":
            (dest / "probed.rs").write_text(main + (ROOT / "builtins/probes.rs").read_text())


if __name__ == "__main__":
    prepare()
