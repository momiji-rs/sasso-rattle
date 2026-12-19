"""Consume evaluated map.set arguments and optionally reuse a private local map."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "callcost-src"
shutil.copytree(BUILD / "reads-src", dest, dirs_exist_ok=True)
file = "eval/meta.rs"
replace(dest, file, "self.eval_builtin_module_call(module, member, args, pos, length)",
        "self.eval_builtin_module_call(module, member, args, pos, length, None)")
anchor = "    fn eval_builtin_module_call("
replace(dest, file, anchor, "    pub(super) fn eval_builtin_module_call(")
anchor = "    ) -> Result<Value, Error> {\n        let mut inline = [Value::Null, Value::Null, Value::Null];"
replace(dest, file, anchor, "        target: Option<&str>,\n" + anchor)
anchor = "                if let Some((name, value)) = trailing {"
replace(dest, file, anchor, """                if member == "set" && module == "map" && trailing.is_none()
                    && !self.options.source_map && matches!(values, [Value::Map(_), _, _])
                    && !crate::stack::trip()
                {
                    self.emit_call_deprecations(member, Some(module), pos, length);
                    let [Value::Map(map), key, value] = inline else { unreachable!() };
                    return Ok(self.set_one(map, key, value, target));
                }
""" + anchor)
with (dest / file).open("a") as out:
    out.write("\n" + (ROOT / "callcost/insert.rs").read_text())
file = "eval/scope.rs"
anchor = "        let val = self.eval_expr(&v.value)?;"
replace(dest, file, anchor, """        #[cfg(set_reuse)]
        let val = self.local_update(v).unwrap_or_else(|| self.eval_expr(&v.value))?;
        #[cfg(not(set_reuse))]
""" + anchor)
with (dest / file).open("a") as out:
    out.write("\n" + (ROOT / "callcost/update.rs").read_text())
(dest / "framework.rs").touch()
