"""Count repeated visits and compare the last eight lexical input snapshots."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "reuse-profile-src"
shutil.copytree(BUILD / "directory-src", dest, dirs_exist_ok=True)
replace(dest, "eval/mod.rs", "mod expr;", "mod expr; mod profile;")
replace(dest, "eval/mod.rs", "pub(crate) struct Evaluator<'a> {",
        "pub(crate) struct Evaluator<'a> { sites: profile::Sites,")
replace(dest, "eval/mod.rs", "        Evaluator {",
        "        Evaluator { sites: Default::default(),")
anchor = "pub(super) fn eval_expr_inner(&mut self, expr: &Expr) -> Result<Value, Error> {"
replace(dest, "eval/expr.rs", anchor, anchor + "\n        super::profile::visit(self,expr);")
plan = (ROOT / "partial/plan.rs").read_text()
(dest / "eval/profile.rs").write_text((ROOT / "reuse/profile.rs").read_text() +
                                      plan[plan.index("fn identical("):plan.index("impl Dependencies")])
(dest / "framework.rs").touch()
