"""Replace only experiment 56's storage policy and expand one candidate's allowlist."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "adaptive-src"
shutil.copytree(BUILD / "chroma-src", dest, dirs_exist_ok=True)
file = "eval/chroma.rs"
replace(dest, file, "values: HashMap<Key, Number>", "values: Pool")
replace(dest, file, "values: HashMap::default()", "values: Pool::default()")
replace(dest, file, "Hit(Number),\n    Miss(Box<Key>),", "Hit(Value),\n    Miss(Inputs),")
replace(dest, file, "let Some(cache) = state.as_ref()", "let Some(cache) = state.as_mut()")
replace(dest, file, "Option<&crate::value::Color>", "Option<&Rc<Color>>")
replace(dest, file, "Some(b.as_ref())", "Some(b)")
replace(dest, file, "second.map(memo::Key::from)", "second.map(|b| memo::Key::from(b.as_ref()))")
replace(dest, file, "let values = &cache.values;", "let values = &mut cache.values;")
replace(dest, file, "values.get(&key)", "values.lookup(&key, f)")
replace(dest, file, "Lookup::Hit(n.clone())", "Lookup::Hit(n)")
replace(dest, file, "values.len() >= 256", "values.table.len() >= LIMIT")
replace(dest, file, "Lookup::Miss(Box::new(key))", "Lookup::Miss((Rc::clone(c), second.cloned()))")
anchor = "            Expr::Func(c) if c.module.is_none() => {"
replace(dest, file, anchor, """            #[cfg(more_values)]
            Expr::Func(c) if c.module.is_some() => {
                let env = &self.owner.env_modules;
                let ns = c.module.as_ref()?;
                if env.used_user_modules.contains_key(ns) { return None; }
                let target = (*env.used_modules.get(ns)?, c.name.as_str());
                if !matches!(target, ("math", "round" | "div") | ("color", "channel")) {
                    return None;
                }
                for a in c.args.iter() {
                    if a.splat || (a.name.is_some() && !(target == ("color", "channel")
                        && a.name.as_deref() == Some("space"))) {
                        return None;
                    }
                    self.expr(&a.value, d + 1)?;
                }
            }
""" + anchor)
path = dest / file
body, end = path.read_text().split("impl Lookup {")
assert "cache.values.insert(*key, n.clone());" in end
path.write_text(body + (ROOT / "adaptive/pool.rs").read_text())
replace(dest, "eval/control_flow.rs", """if let super::chroma::Lookup::Hit(n) = chroma {
            return Ok(Value::Number(n));""", """if let super::chroma::Lookup::Hit(n) = chroma {
            return Ok(n);""")
(dest / "framework.rs").touch()
