"""Add whole-function dispatch to a disposable experiment 13 compiler."""
import shutil
from builtin_source import BUILD, ROOT, replace

if __name__ == "__main__":
    dest = BUILD / "function-src"
    shutil.copytree(BUILD / "aot-src", dest, dirs_exist_ok=True)
    shutil.copyfile(ROOT / "functions/specialize.rs", dest / "eval/specialize.rs")
    replace(dest, "eval/mod.rs", "mod memo;", "mod memo;\npub(crate) mod specialize;")
    replace(dest, "eval/mod.rs", "memo: memo::Memo,", "memo: memo::Memo,\n    special: specialize::Slot,")
    replace(dest, "eval/scope.rs", "memo: Default::default(),",
            "memo: Default::default(),\n            special: Default::default(),")
    flow = "eval/control_flow.rs"
    anchor = "// Arguments evaluate in the CALLER's environment;"
    replace(dest, flow, anchor, """if let Some(v) = super::specialize::leaf(self, func, args) {
            return Ok(v);
        }
        """ + anchor)
    anchor = "// The call frame records the CALL site (this file);"
    replace(dest, flow, anchor, """if let Some(v) = super::specialize::call(self, func, &evaled) {
            if let Some((cache, key)) = memo {
                cache.store(key, &v);
            }
            let mut buffer = evaled.0;
            if buffer.capacity() <= REUSABLE_POSITIONAL_ARGS
                && self.positional_bufs.0.capacity() < buffer.capacity()
            {
                buffer.clear();
                self.positional_bufs = (buffer, arg_spans.positional);
            }
            return Ok(v);
        }
        """ + anchor)
    replace(dest, "framework.rs", "eval::registers::configure(&mode);",
            'eval::registers::configure("native");\n    eval::specialize::configure(&mode);')
    replace(dest, "framework.rs", "eval::registers::report();", "eval::registers::report(); report();")
    replace(dest, "framework.rs", "#[global_allocator]\nstatic ALLOC:", "#[cfg(not(test))]\n#[global_allocator]\nstatic ALLOC:")
    with (dest / "framework.rs").open("a") as out:
        out.write((ROOT / "builtins/probes.rs").read_text())
