#[cfg(test)]
mod plan_checks {
    use super::*;
    use std::cell::RefCell;
    use std::rc::Rc;

    const SOURCE: &str = concat!(
        include_str!("../../plans/compose.scss"),
        include_str!("../../plans/each.scss"),
        include_str!("../../plans/guards.scss")
    );

    fn setup(mode: &str) {
        eval::registers::configure("native");
        eval::specialize::configure("leaf");
        eval::output::configure("pair");
        selector::configure("direct");
        eval::fusion::configure("all");
        eval::plans::configure(mode);
    }

    #[test]
    fn live_helpers_and_late_fallback_preserve_css_and_warnings() {
        let run = |mode| {
            setup(mode);
            let log = Rc::new(RefCell::new(Vec::new()));
            let sink = log.clone();
            let options = Options::default()
                .with_url("guards.scss")
                .with_warn_handler(Rc::new(move |w| {
                    sink.borrow_mut().push(w.formatted.to_owned());
                }));
            let css = compile(SOURCE, &options).unwrap();
            let warnings = log.take();
            assert_eq!(warnings.len(), 4);
            (css, warnings)
        };
        let expected = run("off");
        for mode in ["function", "mixin", "all"] {
            assert_eq!(run(mode), expected, "{mode}");
        }
    }

    #[test]
    fn mapped_compiles_stay_on_the_interpreter() {
        let run = |mode, style| {
            setup(mode);
            let options = Options::default().with_url("guards.scss").with_style(style);
            let result = compile_with_source_map(SOURCE, &options).unwrap();
            (result.css, result.source_map.to_json())
        };
        for style in [OutputStyle::Expanded, OutputStyle::Compressed] {
            let expected = run("off", style);
            for mode in ["function", "mixin", "all"] {
                assert_eq!(run(mode, style), expected, "{mode}");
            }
        }
    }
}
