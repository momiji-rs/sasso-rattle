// The selector.parse builtin immediately converts the parsed selector to
// Sass list parts. Use the same parser and emit those strings as we go.
pub(crate) fn parse_parts(sel: &str) -> Option<Vec<Vec<String>>> {
    parse_list_with(sel, |s| {
        let (mut parts, trailing) = parse_complex_with(s, |out, pending, simples| {
            for comb in pending.drain(..) {
                out.push(comb.as_str().to_string());
            }
            out.push(simples.iter().map(Simple::render).collect());
        })?;
        for comb in trailing {
            parts.push(comb.as_str().to_string());
        }
        Some(parts)
    })
}
