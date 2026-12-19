"""Compile only fixed builtin arguments in a second, independent driver."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "recipe-src"
shutil.copytree(BUILD / "storage-freeze-src", dest, dirs_exist_ok=True)
shutil.copyfile(ROOT / "partial/recipe.rs", dest / "eval/recipe.rs")


def patch(file, old, new):
    replace(dest, file, old, new)


patch("eval/mod.rs", "mod numeric;", "mod numeric;\npub(crate) mod recipe;")
patch("ast.rs", "pub(crate) struct FuncCall {",
      "pub(crate) struct FuncCall { pub recipe: crate::eval::recipe::Slot,")
for file, count in (("parser/value.rs", 5), ("parser/at_rules.rs", 1)):
    p = dest / file
    s = p.read_text()
    anchor = "facts: std::cell::OnceCell::new(),"
    assert s.count(anchor) == count
    p.write_text(s.replace(anchor, "recipe: Default::default()," + anchor))
patch("eval/expr.rs", "                    facts,", "                    facts, recipe: _,")
anchor = "return self.eval_module_call(ns, name, args, *pos, *length);"
patch("eval/expr.rs", anchor, """if let Some(v) = self.residual(f, name) {
                        return Ok(v);
                    }
                    """ + anchor)
anchor = "let (mut pos_args, mut named, call_sep) = self.eval_call_args(args)?;"
patch("eval/expr.rs", anchor, """if via_star.is_none() {
                    if let Some(v) = self.residual(f, canonical) {
                        self.emit_call_deprecations_with(canonical, None, facts.global_replacement,
                            facts.feature_exists, *pos, *length);
                        return Ok(v);
                    }
                }
                """ + anchor)
patch("framework.rs", "selector::configure(&mode);", 'selector::configure("direct"); eval::recipe::configure(&mode);')
