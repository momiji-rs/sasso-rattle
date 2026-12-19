"""Observe actual read-site callbacks separately from Value clones and moves."""
import shutil
import sys
from builtin_source import BUILD, ROOT, replace


def instrument(source):
    dest = BUILD / ("reads-probe-src" if source == "reads" else f"reads-{source}-probe-src")
    shutil.copytree(BUILD / f"{source}-src", dest, dirs_exist_ok=True)
    shutil.copyfile(ROOT / "reads/probe.rs", dest / "reads_probe.rs")
    f = dest / "framework.rs"
    f.write_text(f.read_text() + "\nmod reads_probe;\n")
    replace(dest, "value.rs", "#[derive(Debug, Clone, PartialEq)]\npub(crate) enum Value",
            "#[derive(Debug, PartialEq)]\npub(crate) enum Value")
    clone = (ROOT / "values/census.rs").read_text().replace(
        'crate::probe("clone", self.type_name(), 0);', "crate::reads_probe::cloned(self);")
    with (dest / "value.rs").open("a") as out:
        out.write(clone)
    anchor = "pub(crate) fn without_slash(self) -> Value {"
    replace(dest, "value.rs", anchor, anchor + '\n        crate::probe("strip", crate::reads_probe::kind(&self), 0);')
    file = "eval/slots.rs"
    anchor = "pub(super) fn read_site<T>("
    replace(dest, file, anchor, "#[track_caller]\n    " + anchor)
    anchor = "    ) -> Option<T> {\n        let key = bucket(name);"
    replace(dest, file, anchor, '''    ) -> Option<T> {
        let site = std::panic::Location::caller().file().rsplit('/').next().unwrap().trim_end_matches(".rs");
        let read = |v: &Value| crate::reads_probe::inspect(site, v, read);
        let key = bucket(name);''')
    for tag in ("direct", "walk", "table"):
        anchor = f'note("{tag}", self.scopes.len() - index);'
        replace(dest, file, anchor, anchor + f' crate::probe("route", "{tag}", 0);')
    file = "eval/expr.rs"
    replace(dest, "ast.rs", "pub(crate) enum BinOp {", "#[derive(Debug)]\npub(crate) enum BinOp {")
    anchor = "fn eval_expr_inner(&mut self, expr: &Expr) -> Result<Value, Error> {"
    replace(dest, file, anchor, anchor + '\n        crate::probe("visit", crate::reads_probe::shape(expr), 0);')
    anchor = "if let Some(value) = self.execute_plan(*plan, *op, lhs, rhs) {"
    replace(dest, file, anchor, anchor + '\n                    crate::probe("plan", "hit", 0);')
    anchor = "let l = self.eval_expr(lhs)?;\n                match op {"
    replace(dest, file, anchor, '''crate::probe("fallback", &format!("{:?}:{}:{}", op,
                    crate::reads_probe::shape(lhs), crate::reads_probe::shape(rhs)), 0);
                ''' + anchor)


if __name__ == "__main__":
    instrument(sys.argv[1])
