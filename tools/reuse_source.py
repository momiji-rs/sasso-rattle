"""Reuse one result per eligible builtin site in experiment 20's evaluator."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "reuse-src"
shutil.copytree(BUILD / "directory-src", dest, dirs_exist_ok=True)
shutil.copyfile(ROOT / "reuse/last.rs", dest / "eval/reuse.rs")
replace(dest, "eval/mod.rs", "mod expr;", "mod expr; pub(crate) mod reuse;")
replace(dest, "framework.rs", "eval::slots::configure(&mode);", "eval::reuse::configure(&mode);")


def patch(old, new):
    replace(dest, "eval/recipe.rs", old, new)


patch("RefCell<Option<(Map, Value)>>", "RefCell<Option<reuse::Lookup>>")
patch("Channel(ColorSpace, usize)", "Channel(ColorSpace, usize, Option<reuse::LastChannel>)")
patch("Op::Channel(target, idx)", "Op::Channel(target, idx, reuse::channel().then(Default::default))")
patch("Op::Channel(space, idx)", "Op::Channel(space, idx, cache)")
patch("let mc = convert_modern", "let compute = || { let mc = convert_modern")
patch("Value::Number(channel_number(", "channel_number(")
patch("mc.channels[*idx].unwrap_or(0.0),\n                ))", """mc.channels[*idx].unwrap_or(0.0), ) };
                Value::Number(match cache { Some(last) => last.read(&c,compute), None => compute() })""")
patch("&& map.entries.len() >= 32", "&& (map.entries.len() >= 32 || reuse::small())")
patch("Some((old, result))", "Some(reuse::Lookup::Fixed(old, result))")
patch('note("reused");', 'reuse::note("fixed-hit",name);')
patch("last.replace(Some((map, answer.clone())));",
      'reuse::note("fixed-miss",name); last.replace(Some(reuse::Lookup::Fixed(map, answer.clone())));')
anchor = "dynamic = read(&call.args[1])?;"
patch(anchor, anchor + """
                        if reuse::dynamic() {
                            if let Value::Str(s) = &dynamic {
                                return Some(self.recent_key(&map, &dynamic, &s.text, last, *has, name));
                            }
                        }""")
(dest / "framework.rs").touch()
