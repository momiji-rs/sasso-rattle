#[cfg(test)]
mod fusion_checks {
    use super::*;
    use std::cell::RefCell;
    use std::rc::Rc;

    fn configure(mode: &str) {
        eval::registers::configure("native");
        eval::specialize::configure("leaf");
        eval::output::configure("pair");
        selector::configure("direct");
        candidate::configure(mode);
    }

    #[test]
    fn paired_calls_keep_warnings_and_lazy_branches() {
        let run = |mode| {
            configure(mode);
            let log = Rc::new(RefCell::new(Vec::new()));
            let sink = log.clone();
            let options = Options::default()
                .with_url("guards.scss")
                .with_warn_handler(Rc::new(move |w| {
                    sink.borrow_mut().push(w.formatted.to_owned());
                }));
            let source = include_str!("../../fusion/warnings.scss");
            let css = compile(source, &options).unwrap();
            let warnings = log.take();
            assert!(warnings.iter().any(|s| s.contains("map-has-key")));
            assert!(warnings.iter().any(|s| s.contains("map-get")));
            assert!(warnings.iter().any(|s| s.contains("type-of")));
            (css, warnings)
        };
        let expected = run("base");
        for &mode in CANDIDATES {
            assert_eq!(run(mode), expected, "{mode}");
        }
    }

    #[test]
    fn maps_and_unit_conversions() {
        let run = |mode| {
            configure(mode);
            let src = include_str!("../../fusion/guards.scss");
            let result =
                compile_with_source_map(src, &Options::default().with_url("guards.scss")).unwrap();
            (result.css, result.source_map.to_json())
        };
        let expected = run("base");
        for &mode in CANDIDATES {
            assert_eq!(run(mode), expected, "{mode}");
        }
    }
}
