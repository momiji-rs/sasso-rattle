"""Reuse completed extension products and specialize selector.parse's output."""
import shutil
import sys

from builtin_source import BUILD, ROOT, replace

mode, = sys.argv[1:]
assert mode in ("reuse", "direct")
dest = BUILD / f"finish-{mode}-src"
shutil.copytree(BUILD / "segments-src", dest, dirs_exist_ok=True)
module = dest / "selector/mod.rs"
text = module.read_text()
start = text.index("    // Simplify placeholders inside")
end = text.index("\n}", start)
old = text[start:end]
module.write_text(text[:start] + "    finish_extensions(result)" + text[end:] +
                  "\n" + (ROOT / "finish/filter.rs").read_text() +
                  "\n#[cfg(test)]\nfn original_finish(result: Vec<(Complex, bool)>) -> ExtendResult {\n" +
                  old + "\n}\n")
(dest / "framework.rs").touch()
if mode == "reuse":
    sys.exit()

# Keep the original parser's whitespace, validation, stack guard and pseudo
# normalization. Only the result type and how components are collected differ.
parser = "selector/parse.rs"
replace(dest, "selector/mod.rs", "mod parse;", "mod parse;\npub(crate) use parse::parse_parts;")
replace(dest, parser, "fn parse_list(sel: &str) -> Option<Vec<Complex>> {", """fn parse_list(sel: &str) -> Option<Vec<Complex>> {
    parse_list_with(sel, parse_complex)
}

fn parse_list_with<T>(sel: &str, parse: impl Fn(&str) -> Option<T>) -> Option<Vec<T>> {""")
replace(dest, parser, "out.push(parse_complex(part)?);", "out.push(parse(part)?);")
replace(dest, parser, "fn parse_complex(s: &str) -> Option<Complex> {", """fn parse_complex(s: &str) -> Option<Complex> {
    let (components, trailing) = parse_complex_with(s, |out, pending, simples| {
        out.push(ComplexComponent {
            combinators: std::mem::take(pending),
            compound: Compound { simples: simples.into() },
        });
    })?;
    Some(Complex { components: components.into(), trailing })
}

fn parse_complex_with<T>(
    s: &str,
    append: impl Fn(&mut Vec<T>, &mut Vec<Combinator>, Vec<Simple>),
) -> Option<(Vec<T>, Vec<Combinator>)> {""")
replace(dest, parser, """        let compound = parse_compound(&chars, &mut i)?;
        components.push(ComplexComponent {
            combinators: std::mem::take(&mut pending),
            compound,
        });""", """        let simples = parse_simples(&chars, &mut i)?;
        append(&mut components, &mut pending, simples);""")
replace(dest, parser, """    Some(Complex {
        components: components.into(),
        trailing: pending,
    })""", "    Some((components, pending))")
replace(dest, parser, "fn parse_compound(chars: &[char], i: &mut usize) -> Option<Compound> {",
        """fn parse_compound(chars: &[char], i: &mut usize) -> Option<Compound> {
    Some(Compound { simples: parse_simples(chars, i)?.into() })
}

fn parse_simples(chars: &[char], i: &mut usize) -> Option<Vec<Simple>> {""")
replace(dest, parser, "Some(Compound { simples: simples.into() })", "Some(simples)")
with (dest / parser).open("a") as f:
    f.write("\n" + (ROOT / "finish/parts.rs").read_text())

builtin = "builtins/selector.rs"
replace(dest, builtin, "fn parse_selector_text(text: &str, pname: &str, pos: Pos) -> Result<Vec<Complex>, Error> {",
        """fn parse_selector_text(text: &str, pname: &str, pos: Pos) -> Result<Vec<Complex>, Error> {
    parse_text_with(text, pname, pos, selector::parse_list)
}

fn parse_text_with<T>(text: &str, pname: &str, pos: Pos, parse: impl FnOnce(&str) -> Option<T>) -> Result<T, Error> {""")
replace(dest, builtin, "selector::parse_list(&normalized).ok_or_else", "parse(&normalized).ok_or_else")
replace(dest, builtin, "    let parts = selector::complex_to_list_parts(c);",
        """    parts_to_value(selector::complex_to_list_parts(c))
}

fn parts_to_value(parts: Vec<String>) -> Value {""")
replace(dest, builtin, "    let items: Vec<Value> = complexes.iter().map(complex_to_value).collect();",
        """    comma_value(complexes.iter().map(complex_to_value).collect())
}

fn comma_value(items: Vec<Value>) -> Value {""")
replace(dest, builtin, """    let list = selector_list_arg(params, pos_args, named, 0, pos)?;
    Ok(selectors_to_value(&list))""", """    let v = super::require(params, pos_args, named, 0, pos)?;
    let text = value_to_selector_string(v, params[0], pos)?;
    let parts = parse_text_with(&text, params[0], pos, selector::parse_parts)?;
    Ok(comma_value(parts.into_iter().map(parts_to_value).collect()))""")
