"""Rebuild the experiments from an unmodified, pinned compiler snapshot."""
import shutil
import subprocess as sp

from prepare import BUILD, ROOT

COUNTERS = """
static COUNTS: [std::sync::atomic::AtomicUsize; 6] =
    [const { std::sync::atomic::AtomicUsize::new(0) }; 6];
fn bump(i: usize) {
    COUNTS[i].fetch_add(1, std::sync::atomic::Ordering::Relaxed);
}
"""


def prepare():
    source = BUILD / "eval-upstream/src"
    for engine in ("slots", "tape"):
        dest = BUILD / (engine + "-src")
        shutil.copytree(source, dest, dirs_exist_ok=True)
        sp.run(["patch", "-s", "-p1", "-i", ROOT / "vm" / (engine + ".patch")], cwd=dest, check=True)
        shutil.copyfile(ROOT / "vm" / (engine + ".rs"), dest / "eval" / (engine + ".rs"))
        source = dest
    dest = BUILD / "vm-src"
    shutil.copytree(source, dest, dirs_exist_ok=True)
    expr = dest / "eval/expr.rs"
    anchor = "match self.eval_expr_inner(expr) {"
    assert expr.read_text().count(anchor) == 1
    expr.write_text(expr.read_text().replace(anchor, "crate::bump(3);\n        " + anchor))
    driver = (ROOT / "runtime/framework.rs").read_text().replace(
        'print!("{}", css);', 'print!("{}", css); eprintln!("counts {:?}", COUNTS);')
    (dest / "counts.rs").write_text((dest / "lib.rs").read_text() + COUNTERS + driver)

    install_registers(BUILD / "eval-upstream/src", BUILD / "registers-src", driver)
    install_registers(BUILD / "slots-src", BUILD / "combined-src", driver)


def install_registers(source, dest, driver):
    shutil.copytree(source, dest, dirs_exist_ok=True)
    shutil.copyfile(ROOT / "vm/registers.rs", dest / "eval/registers.rs")
    entry = dest / "eval/mod.rs"
    entry.write_text(entry.read_text().replace("mod scope;", "mod scope;\nmod registers;"))
    flow = dest / "eval/control_flow.rs"
    anchor = "Stmt::While { cond, body } => {\n                    self.push_scope(true);"
    assert flow.read_text().count(anchor) == 1
    flow.write_text(flow.read_text().replace(anchor, """Stmt::While { cond, body } => {
                    if super::registers::attempt(self, cond, body).is_some() {
                        continue;
                    }
                    self.push_scope(true);"""))
    (dest / "counts.rs").write_text((dest / "lib.rs").read_text() + COUNTERS + driver)


if __name__ == "__main__":
    prepare()
