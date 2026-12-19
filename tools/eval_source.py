"""Build a standalone benchmark from the pinned sasso compiler sources."""
import io
from pathlib import Path
import re
import shutil
import subprocess as sp
import tarfile
import tempfile

from prepare import BUILD, PIN, ROOT, SASSO

DEST = ROOT / "evalbench/src"


def generate(src):
    driver = (ROOT / "tools/eval_driver.rs").read_text()
    stock = BUILD / "eval-upstream/src"
    shutil.copytree(src, stock, dirs_exist_ok=True)
    (stock / "main.rs").write_text((src / "lib.rs").read_text() + "\n" + driver)
    if DEST.exists():
        shutil.rmtree(DEST)
    shutil.copytree(src, DEST)
    for name in ("ast.rs", "eval/mod.rs", "value.rs", "selector/mod.rs"):
        path = DEST / name
        text = re.sub(r"^.*assert!\(.*size_of::<.*$", "", path.read_text(), flags=re.M)
        path.write_text(text.replace("    use std::mem::size_of;", ""))
    for name, table in [("musl_math", "musl_math_tables"), ("ryu", "ryu_tables"),
                        ("builtins/colorspace", "builtins/colorspace_matrices")]:
        path = DEST / (name + ".rs")
        data = (DEST / (table + ".rs")).read_text()
        path.write_text(re.sub(r'include!\(.*?\);', lambda _: data, path.read_text()))
    for name in ("math", "string"):
        path = DEST / "builtins" / (name + ".rs")
        path.write_text(path.read_text().replace("use std::cell::Cell;", "")
                        .replace("Cell<u64>", "std::cell::Cell<u64>")
                        .replace("Cell::new(0)", "std::cell::Cell::new(0)"))

    def patch(name, *pairs):
        path = DEST / (name + ".rs")
        text = path.read_text()
        for old, new in pairs:
            assert old in text, (name, old)
            text = text.replace(old, new)
        path.write_text(text)

    patch("eval/mod", ("reparent_nodes(ar.body,", "reparent_nodes(std::mem::take(&mut ar.body),"),
          ("Rc::as_ptr(&origin.module) as usize", "Rc::clone(&origin.module)"))
    patch("eval/modules", ("let ptr = Rc::as_ptr(&module);", ""),
          ("Rc::as_ptr(m) == ptr", "Rc::ptr_eq(m, &module)"))
    patch("eval/at_rules", ("std::ptr::eq(sel.as_slice(), parents)",
                            "sel.len() == parents.len() && sel.as_ptr() == parents.as_ptr()"))
    patch("value", ("""std::ptr::eq(
                std::rc::Rc::as_ptr(a) as *const (),
                std::rc::Rc::as_ptr(b) as *const (),
            )""", "Rc::ptr_eq(a, b)"),
          ("Rc<[Value]>", "Rc<Vec<Value>>"), ("Rc<[CalcNode]>", "Rc<Vec<CalcNode>>"),
          ("List::new([key.clone()", "List::new(vec![key.clone()"))
    patch("builtins/list", ("Rc<[Value]> {\n    items.collect()", "Rc<Vec<Value>> {\n    Rc::new(items.collect())"))
    patch("builtins/math", ("args.iter().map(value_to_calc_node).collect(),",
                           "args.iter().map(value_to_calc_node).collect::<Vec<_>>().into(),"))
    for name, marker in [("builtins/selector", ".collect(),\n                sep: ListSep::Space"),
                         ("builtins/string", ".collect();\n    Ok(Value::List(List {\n        items,"),
                         ("eval/control_flow", "pos_iter.by_ref().map(|(_, v)| v).collect();")]:
        patch(name, (marker, marker.replace(".collect()", ".collect::<Vec<_>>().into()")))
    # Rattle's std has no process spawning. Keep external-oracle tests in sasso.
    for name, test in [("musl_math", "matches_musl_c_oracle"), ("diag", "live_dart_parity")]:
        patch(name, ("fn " + test + "()", "#[cfg(any())]\n    fn " + test + "()"))
    patch("eval/mod", ("forwarded_globals: HashMap<String, usize>", "forwarded_globals: HashMap<String, Rc<Module>>"),
          ("previous == Some(&src_ptr)", "previous.is_some_and(|m| Rc::ptr_eq(m, &src_ptr))"))
    patch("eval/meta", ("let home = first.variable_write_target(name).0;", """
                fn owner<'a>(mut m: &'a Rc<Module>, mut key: &'a str) -> &'a Rc<Module> {
                    while let Some(origin) = m.var_write_origin(key) {
                        m = &origin.module;
                        key = &origin.name;
                    }
                    m
                }
                let home = owner(first, name);"""),
          ("std::ptr::eq(m.variable_write_target(name).0, home)", "Rc::ptr_eq(owner(m, name), home)"))
    # The benchmark never registers host functions. Refuse opaque handles
    # explicitly instead of keeping a thread-local table with a non-total Drop.
    host = DEST / "host_fn.rs"
    text = host.read_text()
    start = text.index("thread_local! {\n    static HANDLES:")
    end = text.index("/// Write an optional channel", start)
    host.write_text(text[:start] + """
pub(crate) fn swap_handles(_: Vec<Value>) -> Vec<Value> { panic!("no benchmark host functions") }
fn push_handle(_: Value) -> usize { panic!("no benchmark host functions") }
fn get_handle(_: usize) -> Result<Value, String> { Err("no benchmark host functions".into()) }
""" + text[end:])
    # Both payloads have a single concrete type at the pinned revision.
    patch("value", ("User(std::rc::Rc<dyn std::any::Any>)", "User(std::rc::Rc<crate::eval::Module>)"),
          ("dyn std::any::Any", "crate::eval::UserCallable"),
          ("user.and_then(|u| u.downcast_ref::<crate::eval::UserCallable>())", "user"))
    patch("eval/mod", ("\nstruct Module {", "\npub(crate) struct Module {"))
    for file in ("eval/expr", "eval/meta"):
        patch(file, (" as Rc<dyn std::any::Any>", ""))
    patch("eval/meta", ("""Rc::clone(user)
                        .downcast::<Module>()
                        .expect("a user module value holds a Module")""", "Rc::clone(user)"),
          ("""Rc::clone(any)
                .downcast::<UserCallable>()
                .map(|c| body_uses_content(&c.def.body))
                .unwrap_or(false)""", "body_uses_content(&any.def.body)"),
          ("if let Ok(callable) = Rc::clone(any).downcast::<UserCallable>() {", "{ let callable = Rc::clone(any);"))
    patch("eval/control_flow", ("""match Rc::clone(any).downcast::<UserCallable>() {
                Ok(c) => c,
                Err(_) => return Err(Error::unpositioned("Undefined mixin.")),
            }""", "Rc::clone(any)"))
    lib = DEST / "lib.rs"
    code = lib.read_text().replace('env!("CARGO_PKG_VERSION")', '"0.23.3"')
    lib.unlink()
    code = code.replace("mod arena;", """#[cfg(feature = "arena")]
mod arena;
#[cfg(not(feature = "arena"))]
mod arena {
    pub struct Scope;
    impl Scope { pub fn enter() -> Self { Scope } }
    pub struct Paused;
    pub fn pause() -> Paused { Paused }
    pub fn leave_no_reset() -> bool { false }
    pub fn reset() {}
}""").replace("pub use arena::", '#[cfg(feature = "arena")]\npub use arena::')
    (DEST / "main.rs").write_text(code + "\n" + driver)


if __name__ == "__main__":
    BUILD.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        data = sp.check_output(["git", "-C", SASSO, "archive", PIN, "core/src",
                                "bench/corpus/generated/large.scss", "bench/corpus/gate"])
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            tar.extractall(tmp, filter="data")
        generate(Path(tmp) / "core/src")
        shutil.copytree(Path(tmp) / "bench/corpus", BUILD / "eval-inputs", dirs_exist_ok=True)
