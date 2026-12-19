#[cfg(test)]
mod product_checks {
    use super::*;

    #[test]
    fn streamed_products_match_eager_weaving_and_flags() {
        let axis = |raw: &str| {
            parse_list(raw)
                .unwrap()
                .iter()
                .enumerate()
                .map(|(i, c)| (to_dart(c), i % 2 == 1))
                .collect::<Vec<_>>()
        };
        let axes = [
            axis(".left, .outer .left, .sibling + .left"),
            axis(".middle, .parent > .middle"),
            axis(".last, .inner .last"),
        ];
        let mut expected = Vec::new();
        for (c, fc) in &axes[2] {
            for (b, fb) in &axes[1] {
                for (a, fa) in &axes[0] {
                    for product in weave(&[a.clone(), b.clone(), c.clone()]) {
                        expected.push((product, *fa || *fb || *fc));
                    }
                }
            }
        }
        let mut actual = Vec::new();
        prune::visit(&axes, |c, flag| actual.push((c.clone(), flag)));
        assert_eq!(actual, expected);
    }

    #[test]
    fn crossing_the_limit_finishes_the_axis_and_ignores_later_axes() {
        let mut axes = [vec![(DComplex::default(), false); 100_000], Vec::new()];
        let mut n = 0;
        prune::visit(&axes, |_, _| n += 1);
        assert_eq!(n, 0);
        axes[0].push((DComplex::default(), true));
        prune::visit(&axes, |_, flag| {
            n += 1;
            assert_eq!(flag, n == 100_001);
        });
        assert_eq!(n, 100_001);
    }
}
