"""Add a loop observer or the guarded evaluator to the freeze build."""
import shutil
import sys
from builtin_source import BUILD, ROOT, replace

profile = sys.argv[1] == "profile"
dest = BUILD / ("partial-profile-src" if profile else "partial-src")
shutil.copytree(BUILD / "storage-freeze-src", dest, dirs_exist_ok=True)


def patch(file, old, new):
    replace(dest, file, old, new)


patch("eval/mod.rs", "mod numeric;", "mod numeric;\npub(crate) mod partial;")
for file, prefix in (("eval/mod.rs", ""), ("eval/control_flow.rs", "super::")):
    for anchor in ("for i in for_indices(start_i, end_i, f.inclusive) {",
                   "for i in 0.." + ("" if prefix else "control_flow::") + "each_len(&items) {",
                   "let mut guard = 0u32;"):
        patch(file, anchor, f"let _active = {prefix}partial::Loop::enter();\n" + anchor)
    if profile:
        patch(file, "Some(c) => self.eval_expr(c)?.is_truthy(),", f"""Some(c) => {{
            if {prefix}partial::Loop::active() {{ crate::probe("branch", "if", 1); }}
            self.eval_expr(c)?.is_truthy()
        }},""")
module = ROOT / ("partial/profile.rs" if profile else "partial/plan.rs")
(dest / "eval/partial.rs").write_text((ROOT / "partial/loops.rs").read_text() + module.read_text())
if profile:
    anchor = "pub(super) fn eval_expr_inner(&mut self, expr: &Expr) -> Result<Value, Error> {"
    patch("eval/expr.rs", anchor, anchor + "\nsuper::partial::observe(expr);")
else:
    from storage_pairs import pairs
    from re import subn

    pairs(dest)
    slot = "crate::eval::partial::Slot"
    pair = "crate::eval::partial::Operands"
    patch("ast.rs", "pub(crate) struct FuncCall {", f"pub(crate) struct FuncCall {{ pub slot: {slot},")
    p = dest / "ast.rs"
    s = p.read_text()
    assert s.count("operands: Box<[Expr; 2]>") == 2
    p.write_text(s.replace("operands: Box<[Expr; 2]>", f"operands: Box<{pair}>"))
    for file, count, calls in (("parser/value.rs", 10, 5), ("parser/at_rules.rs", 2, 1)):
        p = dest / file
        s, n = subn(r"operands: Box::new\(\[(.*), rhs\]\),",
                    rf"operands: Box::new({pair}::new([\1, rhs])),", p.read_text())
        assert n == count and s.count("facts: std::cell::OnceCell::new(),") == calls
        p.write_text(s.replace("facts: std::cell::OnceCell::new(),",
                               "slot: Default::default(), facts: std::cell::OnceCell::new(),"))
    for p in [dest / "ast_writer.rs", *(dest / "eval").glob("*.rs")]:
        s = p.read_text()
        if "operands.as_ref()" in s:
            p.write_text(s.replace("operands.as_ref()", "&operands.items"))
    patch("eval/specialize.rs", "} = &outer[0]", "} = &outer.items[0]")
    patch("eval/specialize.rs", "inner.iter().all", "inner.items.iter().all")
    patch("eval/expr.rs", "                    facts,", "                    facts, slot: _,")
    patch("eval/expr.rs", "match self.eval_expr_inner(expr) {",
          "match if self.partial(expr) {self.eval_partial(expr)} else {self.eval_expr_inner(expr)} {")
    patch("framework.rs", "selector::configure(&mode);", 'selector::configure("direct"); eval::partial::configure(&mode);')
(dest / "framework.rs").touch()
