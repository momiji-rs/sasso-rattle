"""Apply a plan-local selector-list check before or after the existing cache."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "lists-src"
shutil.copytree(BUILD / "dimensions-src", dest, dirs_exist_ok=True)
with (dest / "selector/mod.rs").open("a") as f:
    f.write((ROOT / "lists/guard.rs").read_text())


def patch(anchor, replacement):
    replace(dest, "eval/mod.rs", anchor, replacement)


anchor = """if breaks.is_empty() && list.len()==1 && plan.unrelated(&list[0]) {
            output::count(0);
            return SelectorRewrite::Unchanged;
        }"""
patch(anchor, anchor + """
        if cfg!(before_cache) && plan.unrelated_list(list) {
            return SelectorRewrite::Unchanged;
        }""")
anchor = 'let joined = v.join(", ");'
patch(anchor, """if cfg!(after_cache) && plan.unrelated_list(v) {
                return SelectorRewrite::Unchanged;
            }
            #[cfg(list_counts)]
            crate::probe("lists", "parsed", 0);
            """ + anchor)
for anchor, key in (("if let Some(hit)=key.as_ref().and_then(|k|plan.cached(k)) {", "cached"),
                    ("if plan.independent_rule(&p) {", "independent")):
    patch(anchor, anchor + f'\n #[cfg(list_counts)] crate::probe("lists", "{key}", 0);')
anchor = "let result = crate::selector::extend_selectors(parsed, breaks, plan, scope, extend_base);"
patch(anchor, '#[cfg(list_counts)] crate::probe("lists", "extended", 0);\n    ' + anchor)
(dest / "framework.rs").touch()
