"""Instrument a private copy of the pinned Rust evaluator."""
import shutil

from prepare import BUILD, ROOT
from vm_source import install_registers

SOURCE = BUILD / "eval-upstream/src"


def replace(dest, name, old, new):
    file = dest / name
    text = file.read_text()
    assert text.count(old) == 1, old
    file.write_text(text.replace(old, new))


def instrument():
    dest = BUILD / "calls-src"
    shutil.copytree(SOURCE, dest, dirs_exist_ok=True)
    anchor = "let mut inline = [Value::Null, Value::Null, Value::Null];"
    replace(dest, "eval/meta.rs", anchor, "crate::probe(module, member, args.len());\n        " + anchor)
    anchor = "let saved_env = self.enter_callable(func);"
    replace(dest, "eval/control_flow.rs", anchor, 'crate::probe("user", &func.def.name, args.len());\n        ' + anchor)
    counters(dest, "calls.rs")


def counters(dest, name):
    driver = (ROOT / "runtime/framework.rs").read_text().replace(
        'print!("{}", css);', 'print!("{}", css); report();')
    (dest / name).write_text((dest / "lib.rs").read_text() + (ROOT / "builtins/probes.rs").read_text() + driver)


def direct(dest):
    shutil.copyfile(ROOT / "builtins/direct.rs", dest / "eval/direct.rs")
    replace(dest, "eval/mod.rs", "mod meta;", "mod meta;\nmod direct;")
    replace(dest, "builtins/map.rs", "fn shallow_merge(", "pub(crate) fn shallow_merge(")
    replace(dest, "builtins/color/math.rs", "pub(super) fn channel_number(", "pub(crate) fn channel_number(")
    replace(dest, "builtins/color/mod.rs", "    convert_modern, legacy_alpha_adjust,",
            "    channel_number, convert_modern, legacy_alpha_adjust,")
    replace(dest, "builtins/mod.rs", "mod color;", """mod color;
pub(crate) use color::{channel_number, space_arg};
pub(crate) use map::shallow_merge;""")
    anchor = "self.emit_call_deprecations(member, Some(module), pos, length);"
    replace(dest, "eval/meta.rs", anchor, anchor + """
        if let Some(v) = super::direct::direct(module, member, pos_args, named, pos) {
            return Ok(v);
        }""")


def memo(dest):
    shutil.copyfile(ROOT / "builtins/memo.rs", dest / "eval/memo.rs")
    replace(dest, "eval/mod.rs", "mod scope;", "mod scope;\nmod memo;")
    replace(dest, "eval/mod.rs", "pub(crate) struct UserCallable {",
            "pub(crate) struct UserCallable {\n    memo: memo::Memo,")
    replace(dest, "eval/scope.rs", "Rc::new(UserCallable {",
            "Rc::new(UserCallable {\n            memo: Default::default(),")
    anchor = "// The call frame records the CALL site (this file); the body then runs"
    replace(dest, "eval/control_flow.rs", anchor, """let memo = if self.options.source_map || self.in_plain_css || self.in_supports_declaration {
            None
        } else {
            super::memo::prepare(func, &evaled)
        };
        if let Some((cache, key)) = &memo {
            if let Some(value) = cache.get(key) {
                #[cfg(call_counts)]
                crate::probe("hit", &func.def.name, 1);
                return Ok(value);
            }
        }
        """ + anchor)
    replace(dest, "eval/control_flow.rs", "Some(v) => Ok(v.without_slash()),", """Some(v) => {
                let v = v.without_slash();
                if let Some((cache, key)) = memo {
                    cache.store(key, &v);
                }
                Ok(v)
            },""")


if __name__ == "__main__":
    instrument()
    for engine in ("direct", "memo", "both"):
        dest = BUILD / ("builtin-" + engine + "-src")
        shutil.copytree(SOURCE, dest, dirs_exist_ok=True)
        if engine != "memo":
            direct(dest)
        if engine != "direct":
            memo(dest)
        counters(dest, "counts.rs")
    hybrid = BUILD / "builtin-hybrid-src"
    install_registers(BUILD / "builtin-both-src", hybrid, "")
    counters(hybrid, "counts.rs")
