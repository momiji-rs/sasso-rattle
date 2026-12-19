"""Resolve qualified calls once and guard targets with namespace identities."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "early-src"
shutil.copytree(BUILD / "reuse-src", dest, dirs_exist_ok=True)
shutil.copyfile(ROOT / "early/resolve.rs", dest / "eval/early.rs")


def patch(file, old, new):
    replace(dest, file, old, new)


patch("framework.rs", "eval::reuse::configure(&mode);", "eval::early::configure(&mode);")
patch("eval/mod.rs", "mod expr;", "mod expr; pub(crate) mod early;")
patch("eval/mod.rs", "defined_intrinsics: u8,", "defined_intrinsics: u8, fn_version: u64,")
patch("eval/mod.rs", "defined_intrinsics: 0,", "defined_intrinsics: 0, fn_version: 0,")
for file, anchor in (("eval/scope.rs", "self.defined_intrinsics |= super::intrinsic::mask(&normalize_arg_name(name));"),
                     ("eval/modules.rs", "let mut fns = functions.borrow_mut();")):
    patch(file, anchor, anchor + "\n self.fn_version = self.fn_version.saturating_add(1);")
patch("ast.rs", "pub(crate) struct FuncCall {", "pub(crate) struct FuncCall { pub early: crate::eval::early::Slot,")
for name, count in (("value", 5), ("at_rules", 1)):
    p = dest / f"parser/{name}.rs"
    text = p.read_text()
    assert text.count("recipe: Default::default(),") == count
    p.write_text(text.replace("recipe: Default::default(),", "early: Default::default(), recipe: Default::default(),"))
patch("eval/expr.rs", "facts, recipe: _,", "facts, recipe: _, early: _,")
patch("eval/expr.rs", "if let Some(v) = self.residual(f, name) {", """
                    let owner = match self.resolve_site(f, ns) {
                        Some(early::Resolved::User(func)) => {
                            if early::inline_args() {
                                crate::stack::check_at(*pos, *length)?;
                                if let Some(value) = self.try_template_args(&func, f) {return Ok(value)}
                            }
                            return self.call_function(&func, args, Some((*pos,*length)));
                        }
                        Some(early::Resolved::Forwarded(names)) => {
                            return self.invoke_forwarded(&names.0, &names.1, args, *pos, *length)
                                .map_err(|e|e.with_length_at(*pos,*length));
                        }
                        Some(early::Resolved::Builtin(owner)) => Some(owner),
                        None => None,
                    };
                    if let Some(v) = self.residual(f, name, owner) {""")
patch("eval/expr.rs", "self.residual(f, canonical)", "self.residual(f, canonical, None)")
patch("eval/expr.rs", "self.fused_call(f)", "self.fused_call(f,owner)")
patch("eval/expr.rs", "self.eval_module_call(ns, name, args, *pos, *length)",
      "self.eval_module_call(ns, name, args, *pos, *length, owner)")
patch("eval/recipe.rs", "call: &FuncCall, name: &str)", "call: &FuncCall, name: &str, known: Option<&'static str>)")
patch("eval/recipe.rs", "let owner = if let Some(ns) = module {",
      "let owner = if let Some(m) = known { m } else if let Some(ns) = module {")
patch("eval/intrinsic.rs", "fn fused_call(&self, call: &FuncCall)",
      "fn fused_call(&self, call: &FuncCall, known: Option<&'static str>)")
patch("eval/intrinsic.rs", "match (op, self.builtin_owner(call)?)",
      "match (op, known.or_else(|| self.builtin_owner(call))?)")
patch("eval/meta.rs", "length: usize,\n    ) -> Result<Value, Error> {\n        // A user module bound",
      """length: usize, known: Option<&'static str>,
    ) -> Result<Value, Error> {
        let module = if let Some(owner)=known {owner} else {
        // A user module bound""")
patch("eval/meta.rs", "};\n        // `call_module` canonicalizes", "} };\n        // `call_module` canonicalizes")
patch("eval/meta.rs", "let module = match self.used_modules.get(ns) {", "match self.used_modules.get(ns) {")
anchor = '// Reached through a `@forward "sass:…"`,'
patch("eval/meta.rs", anchor, """self.invoke_forwarded(&owner, &bare, args, pos, length).map(Some)
    }

    pub(super) fn invoke_forwarded(&mut self, owner: &str, bare: &str,
        args: &[CallArg], pos: Pos, length: usize) -> Result<Value, Error> {
        """ + anchor)
patch("eval/meta.rs", "return r.map(Some);", "return r;")
patch("eval/meta.rs", "Ok(Some(v.without_slash()))", "Ok(v.without_slash())")
(dest / "framework.rs").touch()
