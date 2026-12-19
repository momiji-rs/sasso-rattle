"""Layer independent intrinsic switches on the pinned experiment 18 engine."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "intrinsic-src"
shutil.copytree(BUILD / "recipe-src", dest, dirs_exist_ok=True)
shutil.copyfile(ROOT / "intrinsic/ops.rs", dest / "eval/intrinsic.rs")


def patch(file, old, new):
    replace(dest, file, old, new)


def before(file, anchor, addition):
    patch(file, anchor, addition + "\n" + anchor)


patch("framework.rs", "eval::recipe::configure(&mode);", "eval::intrinsic::configure(&mode);")
patch("eval/mod.rs", "mod numeric;", "mod numeric;\npub(crate) mod intrinsic;")
patch("eval/numeric.rs", "fn unitless_leaf(", "pub(super) fn unitless_leaf(")
before("eval/mod.rs", "    current_url_stamp: u32,", "    defined_intrinsics: u8,")
before("eval/mod.rs", "            functions: vec![None],", "            defined_intrinsics: 0,")
before("eval/scope.rs", "        if let Some(frame) = self.functions.last_mut() {",
       "        self.defined_intrinsics |= super::intrinsic::mask(&normalize_arg_name(name));")
anchor = "for (k, v) in forwarded.functions {"
patch("eval/modules.rs", anchor, anchor + "\n self.defined_intrinsics |= super::intrinsic::mask(&k);")
patch("eval/expr.rs", "let user_fn = if facts.dashed {",
      "let user_fn = if facts.dashed || self.absent_function(name) {")
before("eval/expr.rs", "                    return self.eval_module_call(ns, name, args, *pos, *length);",
       "                    if let Some(v) = self.fused_call(f) { return Ok(v); }")
before("eval/expr.rs", "                    if let Some(v) = self.residual(f, canonical) {",
       """                    if canonical == "hsl" {
                        if let Some(v) = self.bound_hsl(f) { return Ok(v); }
                    }""")
before("eval/expr.rs", "                let v = crate::builtins::call_dispatched(",
       """                if canonical == "hsl" && named.is_empty() {
                    if let Some(v) = self.dispatched_hsl(&pos_args, *pos) { return Ok(v); }
                }""")

# Reuse the pinned numeric conversion, clamping and serialization metadata
# verbatim. The guard in ops.rs proves three finite numbers without alpha.
legacy = dest / "builtins/color/legacy.rs"
source = legacy.read_text()
start = source.index("    let h = hsl_hue(", source.index("pub(super) fn fn_hsl("))
end = source.index("\n}", start)
body = source[start:end]
body = body[:body.index("    let a = match &alpha")] + "    let a = 1.0;\n" + body[body.index("    let mut c = Color::from_hsl("):]
legacy.write_text(source + """
pub(crate) fn numeric_hsl(comps: &[Value], pos: Pos) -> Result<Value, Error> {
""" + body + "\n}\n")
before("builtins/mod.rs", "mod color;", "pub(crate) use color::legacy::numeric_hsl;")
(dest / "framework.rs").touch()
