"""Extend experiment 30's bounded memoizer with lexical reads and admission backoff."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "dependencies-src"
shutil.copytree(BUILD / "pathmemo-src", dest, dirs_exist_ok=True)
shutil.copy(ROOT / "dependencies/policy.rs", dest / "eval/policy.rs")
replace(dest, "framework.rs", "eval::pathmemo::configure(&mode);",
        'eval::pathmemo::configure("bounded"); eval::pathmemo::policy(&mode);')
for field, value in (("bool", "pathmemo::Reads"), ("false", "Default::default()")):
    anchor = f"recording_path: {field},"
    replace(dest, "eval/mod.rs", anchor, anchor + f"\n    path_reads: {value},")
replace(dest, "eval/control_flow.rs", "path.finish(func, clean, &v);",
        "path.finish(func, clean, &v, &self.path_reads);")

# Keep the old argument filter, expression whitelist and statement checks.
source = (dest / "eval/pathmemo.rs").read_text()


def section(start, end, replacement):
    assert source.count(start) == source.count(end) == 1
    old = source[source.index(start):source.index(end)]
    replace(dest, "eval/pathmemo.rs", old, replacement)


section("pub(super) type Slot", "pub(super) enum Lookup", 'include!("policy.rs");\n\n')
section("    if let Some(cache) = f.path_cache.get()", '    count("miss", f);', """    if let Some(state) = f.path_cache.get() {
        if let Some(result) = state.query(f, &key, limit) { return result; }
    }
    ev.path_reads.0.borrow_mut().clear();
""")
section("impl Lookup {", "fn pure(", "// Every nested expression must pass, even lazy operands.\n")
anchor = ".any(|s| s.borrow().contains_key(name))"
replace(dest, "eval/pathmemo.rs", anchor, anchor + " || ev.path_reads.record(&ev.scopes[0], name)")
