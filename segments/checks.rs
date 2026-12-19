#[cfg(test)]
mod segment_checks {
    use super::*;
    use std::collections::HashSet;

    #[test]
    fn cloning_and_reparsing_preserve_hash_equality_and_rendering() {
        for raw in [
            ".outer > button.foo.bar:hover + .item",
            "%seed ~ .a:not(.b):is(.d, .f)",
            "[lang=en i] .x .y:nth-child(odd)",
            "> .a >> .b",
            ".test >",
            ">",
        ] {
            let one = parse_list(raw).unwrap();
            let two = parse_list(raw).unwrap();
            let mut seen = HashSet::new();
            assert!(seen.insert(one[0].clone()));
            assert!(seen.contains(&two[0]));
            assert_eq!(one, two);
            let original = one[0].render();
            drop(one);
            assert_eq!(seen.iter().next().unwrap().render(), original);
        }
    }

    #[test]
    fn completed_compounds_are_independent_of_unification() {
        let left = parse_list(".a.b").unwrap();
        let right = parse_list(".b.c").unwrap();
        let snapshot = left.clone();
        let before = left[0].render();
        let a = &left[0].components[0].compound.simples;
        let b = &right[0].components[0].compound.simples;
        let merged = unify_compounds(a, b).unwrap();
        assert!(merged.len() > a.len());
        assert_eq!(snapshot, left);
        assert_eq!(snapshot[0].render(), before);
    }
}
