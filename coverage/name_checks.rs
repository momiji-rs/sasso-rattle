#[cfg(test)]
mod pseudo_name_checks {
    use super::*;

    #[test]
    fn borrowed_names_match_lowercasing() {
        for name in [
            "Before",
            "AFTER",
            "first-LINE",
            "FiRsT-letter",
            "before x",
            "after(foo)",
            "First",
            "hOver",
            "IS(#a)",
            "not(.a)",
            "has(a)",
            "wHeRe(#a)",
            "-X-where(#a)",
            "-Vendor-ANY(.b)",
            "mAtChEs(#a)",
            "-x-other-AnY(.b)",
            "éabc(.a)",
            "🙂(.a)",
        ] {
            let base = name.split(['(', ' ']).next().unwrap().to_ascii_lowercase();
            let expected = matches!(base.as_str(), "before" | "after" | "first-line" | "first-letter");
            assert_eq!(names::legacy(name), expected, "{name}");
            for prefix in [":", "::"] {
                let text = format!("{prefix}{name}");
                assert_eq!(pseudo_specificity(&text), reference_specificity(&text), "{text}");
            }
        }
    }
}
