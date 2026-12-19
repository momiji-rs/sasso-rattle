#[cfg(test)]
mod coverage_checks {
    use super::*;

    #[test]
    fn borrowed_edges_match_the_converted_matcher() {
        let mut cases = vec![Complex::default()];
        for raw in [
            ".a",
            ".a.b",
            "#a",
            "a",
            "*",
            ".a::before",
            ".a::before:hover",
            "> .a",
            ".a >",
            ".a > > .b",
            ".a ~ .x + .b",
            ".a .x > .b",
            ".a + .x ~ .b",
            ".a ~ .x .b",
            ".a .b > .x + .a",
            ".a + .b > .x ~ .a",
            ":is(.a > .b)",
            ":is(.b, .x)",
            ":where(.a ~ .b)",
            ":not(.a)",
            ":has(> .a)",
            ":is(:where(.a .b))",
            ":nth-child(2n of .a)",
            ".a ~ :is(.x + .b)",
            ".a > :is(.b)",
            "[foo]",
            "%p",
        ] {
            cases.extend(parse_list(raw).unwrap_or_else(|| panic!("{raw}")));
        }
        for edge in [" ", " > ", " + ", " ~ ", " ~ + "] {
            for mid in [".x", ".b", ".b.c", ":is(.b,.c)"] {
                for next in [" ", " > ", " + ", " ~ ", " > > "] {
                    cases.extend(parse_list(&format!(".a{edge}{mid}{next}.b")).unwrap());
                }
            }
        }
        for a in &cases {
            for b in &cases {
                let expected = reference::covers(a, b);
                assert_eq!(coverage::covers(a, b), expected, "{a:?} vs {b:?}");
            }
        }
    }
}
