#[cfg(test)]
mod tailguard_checks {
    use super::*;
    use std::cell::RefCell;
    use std::rc::Rc;

    const SOURCE: &str = include_str!("../../tailguard/guards.scss");

    fn setup(mode: &str) {
        eval::registers::configure("native");
        eval::specialize::configure("leaf");
        eval::output::configure("pair");
        selector::configure("direct");
        eval::fusion::configure("all");
        eval::plans::configure("all");
        eval::pathmemo::configure("bounded");
        eval::tailguard::configure(mode);
    }

    #[test]
    fn replay_does_not_suppress_warnings_or_mutations() {
        let run = |mode| {
            setup(mode);
            let log = Rc::new(RefCell::new(Vec::new()));
            let sink = log.clone();
            let importer = FsImporter::new(Vec::new());
            let path = std::env::current_dir()
                .unwrap()
                .join("tailguard/guards.scss");
            let options = Options::default()
                .with_importer(&importer)
                .with_url(path.to_str().unwrap())
                .with_warn_handler(Rc::new(move |w| {
                    sink.borrow_mut().push(w.formatted.to_owned());
                }));
            let css = compile(SOURCE, &options).unwrap();
            let warnings = log.take();
            assert_eq!(
                warnings.iter().filter(|s| s.contains("WARNING: ")).count(),
                2
            );
            (css, warnings)
        };
        let expected = run("off");
        for mode in ["before", "after", "both", "stream"] {
            assert_eq!(run(mode), expected, "{mode}");
        }
    }

    #[test]
    fn maps_and_mapped_diagnostics_are_unchanged() {
        let run = |mode, style| {
            setup(mode);
            let importer = FsImporter::new(Vec::new());
            let path = std::env::current_dir()
                .unwrap()
                .join("tailguard/guards.scss");
            let options = Options::default()
                .with_importer(&importer)
                .with_url(path.to_str().unwrap())
                .with_style(style);
            let result = compile_with_source_map(SOURCE, &options).unwrap();
            let err = compile_with_source_map(include_str!("../../tailguard/error.scss"), &options)
                .err()
                .unwrap();
            (result.css, result.source_map.to_json(), format!("{err:?}"))
        };
        for style in [OutputStyle::Expanded, OutputStyle::Compressed] {
            let expected = run("off", style);
            for mode in ["before", "after", "both", "stream"] {
                assert_eq!(run(mode, style), expected, "{mode}");
            }
        }
    }
}
