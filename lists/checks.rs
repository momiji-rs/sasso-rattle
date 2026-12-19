#[cfg(test)]
mod list_checks {
    use super::*;
    use crate::fxhash::FxHashSet;

    #[test]
    fn canonical_entries_and_targets() {
        let index = Targets(
            [".target", "#item", "main"]
                .into_iter()
                .map(String::from)
                .collect::<FxHashSet<_>>(),
        );
        for entry in [".first", "span#other", ".outer .child:hover", "aside.ok"] {
            assert!(index.misses(entry));
            let parsed = parse_list(entry).unwrap();
            assert_eq!(parsed.len(), 1);
            assert_eq!(parsed[0].render(), entry);
        }
        for entry in [
            ".target",
            ".x.target",
            "#item.text",
            "main:hover",
            "%secret",
            ".a,.b",
            ".a  .b",
            ".a > .b",
            ".a:is(.b,.c)",
            ".a[data-x]",
            ".茶",
            r".a\,b",
        ] {
            assert!(!index.misses(entry), "{entry}");
        }
    }
}
