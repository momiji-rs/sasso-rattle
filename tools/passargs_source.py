"""Pass borrowed argument slices through resolved helper and output plans."""
import shutil

from builtin_source import BUILD, ROOT, replace

dest = BUILD / "passargs-src"
shutil.copytree(BUILD / "reads-src", dest, dirs_exist_ok=True)


def section(file, start, end, change):
    text = (dest / file).read_text()
    pos = text.index(start)
    old = text[pos:text.index(end, pos)]
    replace(dest, file, old, change(old))


file = "eval/plans.rs"
section(file, "    fn gather(", "\n}\n\nfn local(", lambda _: (ROOT / "passargs/gather.rs").read_text().rstrip())
replace(dest, file, "    let mut buf = Vec::new();\n    let initial;",
        "    let initial;")
replace(dest, file, "call.render(owner, &slots, &mut buf)?", "call.render(owner, &slots)?")
replace(dest, file, "c.render(owner, &slots, &mut buf)?", "c.render(owner, &slots)?")
replace(dest, file, "                    c.gather(&slots, &mut buf);", """                    let empty = Value::Null;
                    let mut buf = [&empty; 8];
                    c.gather(&slots, &mut buf);""")
replace(dest, file, "templates::append(&target, &buf, &mut text)?",
        "templates::append(&target, &buf[..c.inputs.len()], &mut text)?")
replace(dest, file, "    let mut row = (Vec::new(), Vec::new(), args.2);",
        "    let empty = Value::Null;\n    let mut row = [&empty; 8];")
replace(dest, file, "include.gather(&slots, &mut row.0);", "include.gather(&slots, &mut row);")
replace(dest, file, "output::include(ev, &helper, &row, sink)",
        "output::positional(ev, &helper, &row[..include.inputs.len()], sink)")
replace(dest, file, "row.0.len()", "include.inputs.len()")

file = "eval/output.rs"
section(file, "    if !enabled(2)", "    let helper = super::templates::lookup", lambda s: """
    if !args.1.is_empty() {
        return None;
    }
    positional(ev, owner, &args.0, sink)
}

pub(super) fn positional(
    ev: &mut Evaluator<'_>,
    owner: &UserCallable,
    args: &[impl std::borrow::Borrow<Value>],
    sink: &mut Sink<'_>,
) -> Option<()> {
""" + s.replace("        || !args.1.is_empty()\n", "").replace("args.0", "args")
       .replace("matches!(a,", "matches!(a.borrow(),")
       .replace("args.get(i).or(", "args.get(i).map(std::borrow::Borrow::borrow).or("))
section(file, "    let params = p", " else {\n        return None;\n    };\n    let text = ev.shared", lambda _: """    // Template compilation accepts at most eight parameters. A caller may
    // repeat a parameter more often, which must fall back to the interpreter.
    let empty = Value::Null;
    let mut params = [&empty; 8];
    let params = params.get_mut(..p.arguments.len())?;
    for (out, &i) in params.iter_mut().zip(&p.arguments) {
        *out = arg(i)?;
    }
    let Value::Str(name) = super::templates::render(&helper, params)?""")

file = "eval/templates.rs"
section(file, "pub(super) fn append(", "// append() may return", lambda s:
        s.replace("args: &[Value]", "args: &[impl std::borrow::Borrow<Value>]")
         .replace("match args.get(*i) {", "match args.get(*i).map(std::borrow::Borrow::borrow) {")
         .replace("                let v = module.upgrade()?.var(name)?.without_slash();", """                #[cfg(pass_member)]
                append_member(module.upgrade()?.as_ref(), name, out)?;
                #[cfg(not(pass_member))]
                let v = module.upgrade()?.var(name)?.without_slash();
                #[cfg(not(pass_member))]"""))
section(file, "#[cfg(splice_append)]\npub(super) fn render(", "    let mut out", lambda s:
        s.replace("args: &[Value]", "args: &[impl std::borrow::Borrow<Value>]"))
with (dest / file).open("a") as out:
    out.write("\n" + (ROOT / "passargs/member.rs").read_text())
(dest / "framework.rs").touch()
