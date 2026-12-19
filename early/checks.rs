#[cfg(test)]
mod early_checks {
    use super::*;

    // Reuse exactly the same call nodes after swapping the @use statement.
    // Ordinary full compiles would parse fresh sites and hide a stale target.
    fn run(mode: &str, initial: &str, replacement: &str, body: &str) -> String {
        eval::registers::configure("native");
        eval::specialize::configure("leaf");
        eval::output::configure("pair");
        selector::configure("direct");
        candidate::configure(mode);
        let importer = FsImporter::new(vec![std::env::current_dir().unwrap().join("early")]);
        let render = |sheet: &ast::Stylesheet| {
            let mut ev = eval::Evaluator::new(eval::EvalOptions {
                style: OutputStyle::Expanded,
                importer: Some(&importer),
                functions: &[],
                cwd: None,
                canonical_cwd: None,
                source: "",
                url: "",
                anonymous_entry: false,
                glyphs: diag::GlyphSet::Ascii,
                warn: None,
                quiet_deps: None,
                silenced_deprecations: &[],
                plain_css: false,
                source_map: false,
            });
            let mut out = Vec::new();
            ev.eval_sheet(sheet, &mut out)
                .map(|_| emit::emit(&out, OutputStyle::Expanded, true))
        };
        let mut sheet = parser::parse(&format!(r#"@use "{initial}" as ns; {body}"#)).unwrap();
        let mut next = parser::parse(&format!(r#"@use "{replacement}" as ns;"#)).unwrap();
        let before = render(&sheet).unwrap();
        std::mem::swap(&mut sheet.stmts[0], &mut next.stmts[0]);
        let after = render(&sheet);
        assert_ne!(Some(&before), after.as_ref().ok());
        format!("{after:?}")
    }

    #[test]
    fn changed_builtin_namespace() {
        let check = |mode| {
            run(
                mode,
                "sass:list",
                "sass:string",
                r#".a { x: ns.length("abc"); }"#,
            )
        };
        let baseline = check("base");
        assert!(baseline.starts_with("Ok("));
        for mode in CANDIDATES {
            assert_eq!(check(mode), baseline);
        }
    }

    #[test]
    fn missing_previously_exported_callable() {
        let check = |mode| run(mode, "library", "tokens", r#".a { x: ns.label("abc"); }"#);
        let baseline = check("base");
        assert!(baseline.starts_with("Err("));
        for mode in CANDIDATES {
            assert_eq!(check(mode), baseline);
        }
    }
}
