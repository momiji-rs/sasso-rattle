"""Try a separate three-value scratch buffer for ordinary global calls."""
import shutil
from builtin_source import BUILD, replace

dest = BUILD / "arg-scratch-src"
shutil.copytree(BUILD / "arguments-src", dest, dirs_exist_ok=True)
for anchor, default in (("    positional_bufs: (Vec<Value>, Vec<VarSpan>),", "Vec<Value>"),
                        ("            positional_bufs: Default::default(),", "Vec::new()")):
    indent = anchor.split("positional_bufs")[0]
    replace(dest, "eval/mod.rs", anchor, anchor + f"\n{indent}global_args: {default},")
anchor = "if !track_spans && args.iter().all(|a| a.name.is_none() && !a.splat) {"
replace(dest, "eval/control_flow.rs", anchor, anchor + """
    // Move the empty buffer out before evaluating any nested argument.
    if !want_spans && !args.is_empty() && args.len() <= REUSABLE_POSITIONAL_ARGS {
        explicit_pos = std::mem::take(&mut self.global_args);
    }""")
anchor = "                Ok(v.without_slash())\n            }\n        }\n    }\n}"
replace(dest, "eval/expr.rs", anchor, """                // Drop the values after dispatch and deprecation reporting.
                // A nested call may already have returned a larger buffer.
                if pos_args.capacity() <= REUSABLE_POSITIONAL_ARGS
                    && pos_args.capacity() > self.global_args.capacity()
                {
                    pos_args.clear();
                    self.global_args = pos_args;
                }
""" + anchor)
(dest / "framework.rs").touch()
