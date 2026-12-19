"""Apply the experiment 6 frame adapter to the experiment 19 compiler."""
import shutil
import subprocess as sp
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "binding-src"
shutil.copytree(BUILD / "positions-src", dest, dirs_exist_ok=True)
patch_text = (ROOT / "vm/slots.patch").read_text()
a = patch_text.index("@@ -39,4")
b = patch_text.index("@@ -110,8")
sp.run(["patch", "-s", "-p1", "--fuzz=0", "--no-backup-if-mismatch"],
       input=patch_text[:a] + patch_text[b:], cwd=dest, text=True, check=True)


def patch(file, old, new):
    replace(dest, file, old, new)


patch("eval/mod.rs", "mod scope;", "mod scope;\npub(crate) mod slots;")
patch("framework.rs", "eval::positions::configure(&mode);", "eval::slots::configure(&mode);")
patch("ast.rs", "hint: std::cell::Cell<u8>", "hint: std::cell::Cell<u16>, version: std::cell::Cell<u32>")
patch("parser/value.rs", "hint: std::cell::Cell::new(u8::MAX)",
      "hint: std::cell::Cell::new(u16::MAX), version: std::cell::Cell::new(0)")
patch("eval/expr.rs", "Expr::Var { name, pos, hint } => match self.lookup_hint(name, hint)",
      "Expr::Var { name, pos, hint, version } => match self.read_site(name, hint, version, Value::clone)")
for file in ("recipe", "intrinsic"):
    patch(f"eval/{file}.rs", "Expr::Var { name, .. } => self.lookup(name).map(Value::without_slash)",
          "Expr::Var { name, hint, version, .. } => self.read_site(name, hint, version, Value::clone).map(Value::without_slash)")
patch("eval/specialize.rs", "Expr::Var { name, .. } => ev.lookup(name)?,",
      "Expr::Var { name, hint, version, .. } => ev.read_site(name, hint, version, Value::clone)?,")
num = dest / "eval/numeric.rs"
s = num.read_text()
a = s.index("            Expr::Var")
b = s.index("\n            _ => None,", a)
s = s[:a] + """            Expr::Var { name, hint, version, .. } => self.read_site(name, hint, version, |v| match v {
                Value::Number(n) if n.is_unitless() => Some(n.value),
                _ => None,
            })?,""" + s[b:]
num.write_text(s)

# All local additions go through Frame::insert. Module globals remain tables
# at index zero and cannot hide any local. Installing a captured chain can.
for file, anchor in [
        ("mod", "pub(crate) fn new(options: EvalOptions<'a>) -> Self {"),
        ("scope", "pub(super) fn enter_callable(&mut self, c: &UserCallable) -> SavedCallerEnv {"),
        ("scope", "pub(super) fn leave_callable(&mut self, saved: SavedCallerEnv) {"),
        ("modules", "pub(super) fn install_env(&mut self, env: ContentEnv) -> ContentEnv {"),
        ("modules", "let saved_scopes = std::mem::replace(&mut self.scopes, vec![new_scope()]);"),
        ("modules", "self.scopes = saved_scopes;")]:
    patch(f"eval/{file}.rs", anchor, anchor + "\n        slots::switch_chain();")
frame = (ROOT / "vm/slots.rs").read_text().split("pub(super) fn local()")[0]
frame = frame.replace("const LIMIT: usize = 8;\npub(super) type Hint = Cell<u8>;", "")
frame = frame.replace("v.len() < LIMIT {", """v.len() < if MODE.get() == Mode::Small {8} else {32} {
                    introduced(&name);""")
frame = frame.replace("let mut map: HashMap", "introduced(&name);\n                    let mut map: HashMap")
frame = frame.replace("Self::Table(map) => {\n                map.insert", """Self::Table(map) => {
                introduced(&name);
                map.insert""")
assert frame.count("introduced(&name)") == 3
(dest / "eval/slots.rs").write_text(frame + (ROOT / "bindings/resolve.rs").read_text())
(dest / "framework.rs").touch()
