"""Change string ownership without changing the Sass interpolation serializer."""
import shutil

from builtin_source import BUILD, ROOT, replace

dest = BUILD / "splice-src"
shutil.copytree(BUILD / "arguments-src", dest, dirs_exist_ok=True)
expr = "eval/expr.rs"
replace(dest, expr, "_ => Ok(Rc::from(self.eval_template_parts(pieces)?)),", "_ => self.shared_parts(pieces),")
replace(dest, expr, "text: interp_checked(&v?)?.into(),", "text: self.shared_interpolation(&v?)?,")
replace(dest, "eval/output.rs", "let text = interp_checked(arg(p.value)?).ok()?;",
        "let text = ev.shared_interpolation(arg(p.value)?).ok()?;")
replace(dest, "eval/output.rs", "text: text.into(),", "text,")
# Extract the original loop so both the owned and reusable buffers follow
# exactly the same expression order and error path.
path = dest / expr
text = path.read_text()
start = text.index("        for piece in pieces {", text.index("    fn eval_template_parts("))
end = text.index("        Ok(s)", start)
loop = text[start:end].replace("interp_checked_into(&mut s,", "interp_checked_into(s,")
path.write_text(text[:start] + """        self.fill_template(pieces, &mut s)?;
        Ok(s)
    }

    #[inline]
    fn fill_template(&mut self, pieces: &[TplPiece], s: &mut String) -> Result<(), Error> {
""" + loop + "        Ok(())" + text[end + len("        Ok(s)"):] +
                "\n" + (ROOT / "splice/shared.rs").read_text())

# Generate the appending version from the original, including the guard
# against helper redefinition, default arguments and live module reads.
path = dest / "eval/templates.rs"
text = path.read_text()
start = text.index("pub(super) fn render(owner:")
body = text[start:]
append = body[:body.index("    Some(Value::Str(SassStr {")]
append = append.replace("fn render(owner: &UserCallable, args: &[Value]) -> Option<Value>",
                        "fn append(owner: &UserCallable, args: &[Value], out: &mut String) -> Option<bool>")
append = append.replace("let mut out = String::with_capacity(plan.capacity + 5);",
                        "let start = out.len();\n    out.reserve(plan.capacity + 5);")
append = append.replace("interp_checked_into(&mut out,", "interp_checked_into(out,")
append = append.replace("!out.is_ascii() || out.contains(", "!out[start..].is_ascii() || out[start..].contains(")
append += "    Some(plan.wrapper.is_none() && plan.quoted)\n}\n"
path.write_text(text[:start] + "#[cfg(not(splice_append))]\n" + body +
                "\n#[cfg(splice_append)]\n" + append + (ROOT / "splice/append.rs").read_text())

replace(dest, "eval/control_flow.rs",
        "if let Some(result) = super::templates::render(func, &evaled.0).or_else(|| super::plans::render(func, &evaled.0)) {",
        """#[cfg(splice_append)]
            let rendered = super::templates::render_buffered(func, &evaled.0, &mut self.css_buf);
            #[cfg(not(splice_append))]
            let rendered = super::templates::render(func, &evaled.0);
            if let Some(result) = rendered.or_else(|| super::plans::render(func, &evaled.0)) {""")
anchor = "                interp_checked_into(&mut text, &c.render(owner, &slots, &mut buf)?).ok()?"
replace(dest, "eval/plans.rs", anchor, """                #[cfg(splice_append)]
                {
                    let target = templates::lookup(owner, &c.name)?;
                    c.gather(&slots, &mut buf);
                    #[cfg(splice_counts)]
                    let before = text.len();
                    templates::append(&target, &buf, &mut text)?;
                    #[cfg(splice_counts)]
                    crate::probe("helper", "append", text.len() - before);
                }
                #[cfg(not(splice_append))]
""" + anchor + ";")
(dest / "framework.rs").touch()
