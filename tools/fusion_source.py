"""Add local operator fusions to a private copy of the early binding build."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "fusion-src"
shutil.copytree(BUILD / "early-src", dest, dirs_exist_ok=True)
shutil.copyfile(ROOT / "fusion/operators.rs", dest / "eval/fusion.rs")
with (dest / "eval/recipe.rs").open("a") as f:
    f.write((ROOT / "fusion/operands.rs").read_text())


def patch(file, old, new):
    replace(dest, file, old, new)


patch("framework.rs", "eval::early::configure(&mode);", "eval::fusion::configure(&mode);")
patch("eval/mod.rs", "mod expr;", "mod expr; pub(crate) mod fusion;")
patch("eval/reuse.rs", "pub(super) enum Lookup {", "pub(super) enum Lookup { Pair(Entries, Option<usize>),")
anchor = "// `and`/`or` short-circuit and yield a value, so the"
patch("eval/expr.rs", anchor, """if let Some(value) = self.fuse_binary(*op, lhs, rhs) {
                    return Ok(value);
                }
                """ + anchor)
anchor = "let branch = if self.eval_expr(&condition.value)?.is_truthy() {"
patch("eval/control_flow.rs", anchor, """if let Some(selected) = self.paired_if(&condition.value,&if_true.value) {
                    return match selected {
                        Some(v) => Ok(v),
                        None => self.eval_expr(&if_false.value).map(Value::without_slash),
                    };
                }
                """ + anchor)
(dest / "framework.rs").touch()
