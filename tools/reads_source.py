"""Project top-level slash values and borrow plain strings during interpolation."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "reads-src"
shutil.copytree(BUILD / "coverage-names-src", dest, dirs_exist_ok=True)
# Every successful read returns immediately. Allow the callback to own a mutable output buffer.
replace(dest, "eval/slots.rs", "read: impl Fn(&Value) -> T,", "read: impl FnOnce(&Value) -> T,")
file = "value.rs"
anchor = "    pub(crate) fn without_slash(self) -> Value {"
replace(dest, file, anchor, """    #[cfg_attr(read_cold, inline(always))]
""" + anchor + """
        #[cfg(read_cold)]
        return if matches!(self, Self::Slash(..)) { self.take_slash() } else { self };
        #[cfg(not(read_cold))]""")
with (dest / file).open("a") as out:
    out.write("\n" + (ROOT / "reads/value.rs").read_text())
for module in ("recipe", "intrinsic"):
    replace(dest, f"eval/{module}.rs", "self.read_site(name, hint, Value::clone).map(Value::without_slash)",
            "self.read_site(name, hint, Value::read_binding)")
file = "eval/expr.rs"
replace(dest, file, """match self.read_site(name, hint, Value::clone) {
                // `lookup` already returns an owned clone out of the scope;
                // `without_slash` consumes it, so a second clone is wasted.
                Some(v) => Ok(v.without_slash()),""",
        """match self.read_site(name, hint, Value::read_binding) {
                Some(v) => Ok(v),""")
anchor = "                    let v = self.eval_expr(e)?;\n                    interp_checked_into(s, &v)?;"
replace(dest, file, anchor, """                    #[cfg(read_text)]
                    if self.use_string(e, |text| s.push_str(text))?.is_some() {
                        continue;
                    }
""" + anchor)
anchor = "            let v = self.eval_expr(inner)?;\n            return self.shared_interpolation(&v);"
replace(dest, file, anchor, """            #[cfg(read_text)]
            if let Some(text) = self.use_string(inner, Rc::clone)? {
                return Ok(text);
            }
""" + anchor)
anchor = "            Expr::Interp(inner) => {"
replace(dest, file, anchor, anchor + """
                #[cfg(read_text)]
                if let Some(text) = self.use_string(inner, Rc::clone)? {
                    return Ok(Value::Str(SassStr { text, quoted: false }));
                }""")
with (dest / file).open("a") as out:
    out.write("\n" + (ROOT / "reads/interpolation.rs").read_text())
(dest / "framework.rs").touch()
