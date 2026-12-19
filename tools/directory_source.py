"""Publish local addresses when variables are declared or parameters bound."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "directory-src"
shutil.copytree(BUILD / "binding-src", dest, dirs_exist_ok=True)


def patch(file, old, new):
    replace(dest, file, old, new)


patch("eval/mod.rs", "pub(crate) struct Evaluator<'a> {",
      "pub(crate) struct Evaluator<'a> { _reset_directory: slots::ResetOnExit,")
patch("eval/mod.rs", "        Evaluator {", "        Evaluator { _reset_directory: slots::ResetOnExit,")
patch("ast.rs", ", version: std::cell::Cell<u32>", "")
patch("parser/value.rs", ", version: std::cell::Cell::new(0)", "")
for file in ("expr", "intrinsic", "numeric", "recipe", "specialize"):
    p = dest / f"eval/{file}.rs"
    s = p.read_text()
    assert s.count("hint, version") == 2
    p.write_text(s.replace("hint, version", "hint"))

slots = dest / "eval/slots.rs"
base = slots.read_text().split("// AST sites keep locations only.")[0]
slots.write_text(base + (ROOT / "bindings/directory.rs").read_text())
patch("eval/slots.rs", "pub(super) fn insert(&mut self, name: String, val: Value) {",
      """pub(super) fn insert(&mut self, name: String, val: Value) {
        self.insert_at(name, val, 0);
    }
    pub(super) fn insert_at(&mut self, name: String, val: Value, index: usize) {""")
patch("eval/slots.rs", "if MODE.get() == Mode::Small {8} else {32}",
      "if MODE.get() == Mode::Expand {64} else {32}")
patch("eval/slots.rs", "introduced(&name);\n                    v.push",
      "introduced(&name, index, v.len());\n                    v.push")
s = slots.read_text()
assert s.count("introduced(&name);") == 2
slots.write_text(s.replace("introduced(&name);", "introduced(&name, 0, 0);"))
patch("eval/scope.rs", "scope.borrow_mut().insert(name.to_owned(), val);",
      "scope.borrow_mut().insert_at(name.to_owned(), val, self.scopes.len()-1);")
patch("eval/scope.rs", """if let Some(sc) = self.scopes.last_mut() {
            sc.borrow_mut().bind(name, val);""",
      """if let Some(sc) = self.scopes.last() {
            let mut frame = sc.borrow_mut();
            if let Some(old) = frame.get_mut(name) { *old = val; }
            else { frame.insert_at(name.to_owned(), val, self.scopes.len()-1); }""")
patch("eval/control_flow.rs", "sc.borrow_mut().insert(param.name.as_ref().to_owned(), val);",
      "sc.borrow_mut().insert_at(param.name.as_ref().to_owned(), val, self.scopes.len()-1);")
anchor = "pub(super) fn assign(&mut self, name: &str, val: Value, span: VarSpan) {"
patch("eval/scope.rs", anchor, anchor + "\n        let Err(val) = self.write_site(name,val) else {return};")
(dest / "framework.rs").touch()
