// Preserve the order of pseudo simplification and placeholder filtering.
// Parsing a pseudo argument can trip the selector stack guard even if
// another component will cause the whole selector to be dropped.
fn finish_extensions(result: Vec<(Complex, bool)>) -> ExtendResult {
    let mut selectors = Vec::new();
    let mut breaks = Vec::new();
    for (mut complex, line_break) in result {
        let mut placeholder = false;
        let rewrite = complex.components.iter().any(|part| {
            let atoms = &part.compound.simples;
            atoms.is_empty()
                || atoms.iter().any(|s| {
                    placeholder |= s.is_placeholder();
                    matches!(s, Simple::Pseudo(text) if text.contains('%'))
                })
        });
        #[cfg(finish_counts)]
        crate::probe(
            "finish",
            if rewrite {
                "rewrite"
            } else if placeholder {
                "drop"
            } else {
                "reuse"
            },
            complex.components.len(),
        );
        if rewrite {
            complex = match simplify_pseudo_placeholders(&complex) {
                Some(c) if !c.has_placeholder() => c,
                _ => continue,
            };
        } else if placeholder {
            continue;
        } else {
            // The original simplifier builds every result with no trailing
            // combinators, including combinator-only input. Keep leading runs.
            complex.trailing.clear();
        }
        selectors.push(complex);
        breaks.push(line_break);
    }
    ExtendResult {
        all_placeholders: selectors.is_empty(),
        selectors,
        breaks,
    }
}
