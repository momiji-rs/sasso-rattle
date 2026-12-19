"""Build a private AST with parse-time operator and lazy-branch classifications."""
import re
import shutil

from builtin_source import BUILD, ROOT, replace

dest = BUILD / "dispatch-src"
shutil.copytree(BUILD / "fusion-src", dest, dirs_exist_ok=True)
shutil.copyfile(ROOT / "dispatch/plan.rs", dest / "plan.rs")


def patch(path, before, after):
    replace(dest, path, before, after)


patch("framework.rs", "mod ast;", "mod ast; mod plan;")
patch("ast.rs", "Binary {\n        op: BinOp,", "Binary {\n        plan: crate::plan::Plan, op: BinOp,")
patch("ast.rs", "pub(crate) struct CallArg {", "pub(crate) struct CallArg { pub paired: bool,")
patch("eval/calc.rs", "Expr::Binary { op, lhs, rhs, pos }", "Expr::Binary { op, lhs, rhs, pos, .. }")

# Classify before moving either operand into a box. All ten constructors
# must participate, including the parser's special negative-number split.
def classify(match):
    op = match[1] or "op"
    return "Expr::Binary { plan: crate::plan::classify(" + op + ", &" + match[2] + ", &rhs)," + match[0][14:]


for path, expected in [("parser/value.rs", 8), ("parser/at_rules.rs", 2)]:
    file = dest / path
    code, n = re.subn(r"Expr::Binary \{\s+op(?:: (BinOp::\w+))?,\s+lhs: Box::new\((\w+)\),", classify, file.read_text())
    assert n == expected
    file.write_text(code)
file = dest / "parser/value.rs"
assert file.read_text().count("CallArg {") == 2
file.write_text(file.read_text().replace("CallArg {", "CallArg { paired: false,"))
anchor = "let args = self.parse_args_after_paren()?;\n        Ok(Expr::Func(Box::new(FuncCall {"
patch("parser/value.rs", anchor, anchor.replace("let args", "let mut args").replace(
    "        Ok(", "        crate::plan::mark_pair(&name, &mut args);\n        Ok("))
patch("eval/control_flow.rs", "if let Some(selected) = self.paired_if(&condition.value,&if_true.value) {",
      "if let Some(selected) = condition.paired.then(|| self.paired_if(&condition.value,&if_true.value)).flatten() {")
patch("eval/expr.rs", """Expr::Binary { op, lhs, rhs, pos } => {
                if let Some(value) = self.quick_binary(*op, lhs, rhs) {
                    return Ok(value);
                }
                if let Some(value) = self.fuse_binary(*op, lhs, rhs) {""",
      """Expr::Binary { op, lhs, rhs, pos, plan } => {
                if let Some(value) = self.execute_plan(*plan, *op, lhs, rhs) {""")
with (dest / "eval/fusion.rs").open("a") as f:
    f.write((ROOT / "dispatch/execute.rs").read_text())
# Keep all environment-dependent checks. Only the direct variant drops
# redundant syntax checks for callers that always carry the parser tag.
patch("eval/fusion.rs", "if !positional(f) {", "if cfg!(filter) && !positional(f) {")
patch("eval/fusion.rs", 'if get.name != "get" {', 'if cfg!(filter) && get.name != "get" {')
patch("eval/fusion.rs", '''if has.name != "map-has-key"
            || get.name != "map-get"
            || !self.global_available(has)
            || !self.global_available(get)
            || !positional(has)
            || !positional(get)''', '''if !self.global_available(has) || !self.global_available(get)
            || (cfg!(filter) && (has.name != "map-has-key" || get.name != "map-get"
                || !positional(has) || !positional(get)))''')
patch("eval/fusion.rs", "if name != other || text(&k.value)? != text(&j.value)? {",
      "if cfg!(filter) && (name != other || text(&k.value)? != text(&j.value)?) {")
(dest / "framework.rs").touch()
