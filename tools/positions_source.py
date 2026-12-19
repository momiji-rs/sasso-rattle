"""Reuse the position index for fused list queries and two-argument map reads."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "positions-src"
shutil.copytree(BUILD / "intrinsic-src", dest, dirs_exist_ok=True)
shutil.copyfile(ROOT / "intrinsic/positions.rs", dest / "eval/positions.rs")


def patch(file, old, new):
    replace(dest, file, old, new)


patch("framework.rs", "eval::intrinsic::configure(&mode);", "eval::positions::configure(&mode);")
patch("eval/mod.rs", "mod numeric;", "mod numeric;\npub(crate) mod positions;")
patch("eval/mod.rs", "    defined_intrinsics: u8,",
      "    key_positions: RefCell<Option<Box<positions::Cache>>>,\n    defined_intrinsics: u8,")
patch("eval/mod.rs", "            defined_intrinsics: 0,",
      "            key_positions: Default::default(),\n            defined_intrinsics: 0,")
patch("eval/intrinsic.rs", "map.entries.iter().position(|(k, _)| k.sass_eq(&key))",
      "self.key_position(&map, &key)")
patch("eval/recipe.rs", "let entry = map.get(key);", "let entry = self.indexed_get(&map, key);")
anchor = "if let Some(v) = super::direct::direct(module, member, pos_args, named, pos) {"
patch("eval/meta.rs", anchor, """if let ("map", "get" | "has-key", [Value::Map(map), key], []) =
            (module, member, pos_args, named) {
            let entry = self.indexed_get(map, key);
            return Ok(if member == "has-key" {Value::Bool(entry.is_some())}
                      else {entry.cloned().unwrap_or(Value::Null).without_slash()});
        }
        """ + anchor)
(dest / "framework.rs").touch()
