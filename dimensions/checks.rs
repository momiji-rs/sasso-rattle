#[cfg(test)]
mod dimensions_checks {
    use super::*;

    fn setup() {
        eval::registers::configure("native");
        eval::specialize::configure("leaf");
        eval::output::configure("pair");
        selector::configure("direct");
        candidate::configure("all");
    }

    #[test]
    fn ordinary_and_mapped_css_match_across_unit_changes() {
        setup();
        let source = include_str!("../../dimensions/guards.scss");
        for style in [OutputStyle::Expanded, OutputStyle::Compressed] {
            let options = Options::default().with_style(style).with_url("guards.scss");
            let plain = compile(source, &options).unwrap();
            let mapped = compile_with_source_map(source, &options).unwrap();
            assert_eq!(plain, mapped.css);
        }
    }

    #[test]
    fn preserve_unit_failures_when_fast_path_disabled_by_maps() {
        setup();
        for source in [
            include_str!("../../dimensions/late-error.scss"),
            include_str!("../../dimensions/complex-error.scss"),
        ] {
            let opts = Options::default().with_url("error.scss");
            let a = compile(source, &opts).unwrap_err();
            let b = compile_with_source_map(source, &opts).err().unwrap();
            assert_eq!(format!("{a:?}"), format!("{b:?}"));
        }
    }
}
