#[cfg(test)]
mod finish_checks {
    use super::*;

    fn compare(input: Vec<(Complex, bool)>) {
        let expected = original_finish(input.clone());
        let actual = finish_extensions(input);
        assert_eq!(actual.selectors, expected.selectors);
        assert_eq!(actual.breaks, expected.breaks);
        assert_eq!(actual.all_placeholders, expected.all_placeholders);
    }

    #[test]
    fn filter_preserves_order_breaks_and_empty_results() {
        compare(vec![]);
        let mut cases = Vec::new();
        for raw in [
            "%only",
            ".x %base",
            ">",
            "~ ~ a + b > +",
            "a.b:hover",
            "a:not(%never)",
            ":not(%never)",
            ".x:is(%dead)",
            ":where(.foo, %other)",
            ".x:has(%gone)",
            "[data-x='5%']",
            ":is([x='5%'], .keep)",
            "%p:not(%q)",
            ".a:is(%x) %p",
        ] {
            let c = parse_complex(raw).unwrap();
            compare(vec![(c.clone(), true)]);
            cases.push((c, cases.len() % 2 == 0));
        }
        compare(cases);
    }

    #[test]
    fn empty_compound_uses_original_fallback() {
        let c = Complex {
            components: vec![ComplexComponent {
                combinators: vec![],
                compound: Compound {
                    simples: Vec::new().into(),
                },
            }]
            .into(),
            trailing: vec![Combinator::Child],
        };
        compare(vec![(c, true)]);
    }

    #[cfg(direct_parts)]
    #[test]
    fn parsed_parts_match_structured_serialization() {
        for raw in [
            "",
            ",",
            ".a,,.b,",
            ">",
            "a + > ",
            "~ ~ b c",
            "[foo = 'x y'] .a:hover",
            "ns|* > *|h2 + |h3",
            ".α#β, .δ:not(%x, .y)",
            "div:nth-child(2n + 1)",
            ".x\\:y .z",
            ".a[attr=5",
            "#",
            ".",
            ":is(.x",
            "%p > a",
        ] {
            let expected = parse_list(raw).map(|cs| cs.iter().map(complex_to_list_parts).collect());
            assert_eq!(parse_parts(raw), expected, "{raw}");
        }
    }
}
