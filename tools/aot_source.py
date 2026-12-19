"""Add the native dispatch hook to a disposable experiment 12 source tree."""
import shutil
from builtin_source import BUILD, ROOT, replace

if __name__ == "__main__":
    dest = BUILD / "aot-src"
    shutil.copytree(BUILD / "value-numeric-src", dest, dirs_exist_ok=True)
    replace(dest, "ast.rs", "While { cond: Expr, body: Box<[Stmt]> },",
            "While { cond: Expr, body: Box<[Stmt]>, plan: crate::eval::registers::Slot },")
    replace(dest, "parser/control_flow.rs", "Ok(Stmt::While { cond, body })",
            "Ok(Stmt::While { cond, body, plan: Default::default() })")
    for file in ("ast_writer.rs", "eval/mod.rs", "eval/registers.rs"):
        replace(dest, file, "Stmt::While { cond, body }", "Stmt::While { cond, body, .. }")
    replace(dest, "eval/mod.rs", "mod registers;", "pub(crate) mod registers;")
    replace(dest, "eval/control_flow.rs", "Stmt::While { cond, body }", "Stmt::While { cond, body, plan }")
    replace(dest, "eval/control_flow.rs", "registers::attempt(self, cond, body)",
            "registers::attempt(self, cond, body, plan)")
    file = dest / "eval/registers.rs"
    text, marker, _ = file.read_text().partition("pub(super) fn attempt")
    assert marker
    text = text.replace("fn run(&mut self)", "fn run(code: &[Op], r: &mut [f64])")
    text = text.replace("        let r = &mut self.values;", "").replace("self.code.get(pc)", "code.get(pc)")
    file.write_text(text + (ROOT / "aot/dispatch.rs").read_text())
    driver = (ROOT / "runtime/framework.rs").read_text()
    start, end = driver.index("    let style"), driver.index("    let run")
    driver = driver[:start] + """    eval::registers::configure(&mode);
    let style = if mode.ends_with("-c") { OutputStyle::Compressed } else { OutputStyle::Expanded };
""" + driver[end:]
    driver = driver.replace("let css = run();", "let css = run();\n    eval::registers::report();")
    (dest / "framework.rs").write_text((dest / "lib.rs").read_text() + driver)
