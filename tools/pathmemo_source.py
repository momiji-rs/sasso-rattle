"""Install per-closure string memoization in the experiment 29 compiler."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "pathmemo-src"
shutil.copytree(BUILD / "plans-src", dest, dirs_exist_ok=True)
shutil.copy(ROOT / "pathmemo/cache.rs", dest / "eval/pathmemo.rs")
for file, anchor, extra in (
    ("eval/mod.rs", "pub(crate) mod plans;", "pub(crate) mod pathmemo;"),
    ("eval/mod.rs", "plan: plans::Slot,", "path_cache: pathmemo::Slot,"),
    ("eval/scope.rs", "plan: Default::default(),", "path_cache: Default::default(),"),
    ("eval/mod.rs", "defined_intrinsics: u8, fn_version: u64,", "recording_path: bool,"),
    ("eval/mod.rs", "defined_intrinsics: 0, fn_version: 0,", "recording_path: false,"),
    ("eval/mod.rs", "fn emit_deprecation(&mut self, dep: &crate::deprecation::Deprecation, pos: Pos, len: usize) {",
     "self.recording_path = false;"),
):
    replace(dest, file, anchor, anchor + "\n    " + extra)
replace(dest, "framework.rs", "eval::plans::configure(&mode);",
        'eval::plans::configure("all"); eval::pathmemo::configure(&mode);')


def patch(anchor, replacement):
    replace(dest, "eval/control_flow.rs", anchor, replacement)


# A nested function entry invalidates its caller before any shortcut runs.
# Only an eligible miss sets the flag, and every body clears it on exit.
anchor = "if let Some(v) = super::specialize::leaf(self, func, args) {"
patch(anchor, "self.recording_path = false;\n        " + anchor)
anchor = "// The call frame records the CALL site (this file); the body then runs"
patch(anchor, """let path = super::pathmemo::lookup(self, func, &evaled);
        if let super::pathmemo::Lookup::Hit(n) = path {
            let mut buffer = evaled.0;
            if buffer.capacity() <= REUSABLE_POSITIONAL_ARGS
                && self.positional_bufs.0.capacity() < buffer.capacity() {
                buffer.clear();
                self.positional_bufs = (buffer, arg_spans.positional);
            }
            return Ok(Value::Number(n));
        }
        let mut clean = false;
        """ + anchor)
anchor = "let r = self.run_fn_body(&func.def.body);"
patch(anchor, """self.recording_path = matches!(path, super::pathmemo::Lookup::Miss(_));
                """ + anchor + """
                clean = std::mem::take(&mut self.recording_path);""")
anchor = "let v = v.without_slash();\n                if let Some((cache, key)) = memo {"
patch(anchor, anchor.replace("if let", "path.finish(func, clean, &v);\n                if let"))
anchor = "for stmt in stmts {\n            match stmt {\n                Stmt::VarDecl(v) => self.apply_var(v)?,"
patch(anchor, anchor.replace("match stmt", """if self.recording_path && !super::pathmemo::safe_step(self, stmt) {
                self.recording_path = false;
            }
            match stmt"""))
