#[cfg(test)]
mod intrinsic_checks {
    use super::*;
    use std::cell::{Cell, RefCell};
    use std::rc::Rc;

    fn select(mode: &str) {
        eval::registers::configure("native");
        eval::specialize::configure("leaf");
        eval::output::configure("pair");
        selector::configure("direct");
        candidate::configure(mode);
    }

    const SOURCE: &str = r#"
        @use "sass:list";
        @use "sass:map";
        @use "sass:math";
        $data: (a: 1, b: 2, c: null);
        $h: 300deg;
        $s: 60%;
        $l: 20%;
        @each $key in c, a, b {
            .v-#{$key} {
                y: list.index(map.keys($data), $key);
                tone: hsl($h, $s, $l);
                q: math.div((3 + 0.5), (4 + 0.5));
            }
        }
    "#;

    #[test]
    fn hsl_override_and_mappings() {
        let run = |mode, host| {
            select(mode);
            let calls = Rc::new(Cell::new(0));
            let mut opts = Options::default().with_url("intrinsic.scss");
            if host {
                let count = calls.clone();
                opts = opts.with_function(
                    "hsl($h, $s, $l)",
                    Rc::new(move |_| {
                        count.set(count.get() + 1);
                        host_fn::serialize_one(&value::Value::Number(value::Number::unitless(
                            count.get() as f64,
                        )))
                    }),
                );
            }
            let css = compile(SOURCE, &opts).unwrap();
            let plain_calls = calls.get();
            let mapped = compile_with_source_map(SOURCE, &opts).unwrap();
            (
                css,
                mapped.css,
                mapped.source_map.to_json(),
                plain_calls,
                calls.get(),
            )
        };
        for host in [false, true] {
            let baseline = run("base", host);
            if host {
                assert_eq!((baseline.3, baseline.4), (3, 6));
            }
            for &mode in CANDIDATES {
                assert_eq!(baseline, run(mode, host), "{mode}");
            }
        }
    }

    #[test]
    fn errors_and_effects() {
        let run = |mode, src: &str| {
            select(mode);
            let warnings = Rc::new(RefCell::new(Vec::new()));
            let log = warnings.clone();
            let opts = Options::default()
                .with_url("invalid.scss")
                .with_warn_handler(Rc::new(move |w| {
                    log.borrow_mut().push(w.formatted.to_owned())
                }));
            let result = compile(src, &opts).map_err(|err| format!("{err:?}"));
            (result, warnings.take())
        };
        for src in [
            r#"$h: 1; $s: 20%; @each $l in 50%, "bad" {.a {x:hsl($h,$s,$l);}}"#,
            r#"@use "sass:list"; @use "sass:map"; $k: a; $t: (a:1);
               .a{x:list.index(map.keys($t),$k); $t: 2; y:list.index(map.keys($t),$k);}"#,
            r#"@use "sass:math"; @function f(){@warn "once"; @return 2;}
               .a{x:math.div((f() + 1), ($missing + 1));}"#,
            r#"$h: 2; .a{x:hsl($h,20%);}"#,
            // Dart Sass 1.104.1 rejects this duplicate (2026-12-19).
            // Stock accepts it. Verify the fallback without pinning that gap.
            r#"$h: 2; .a{x:hsl($h,20%,30%,$hue:4);}"#,
        ] {
            let baseline = run("base", src);
            if !src.contains("$hue:4") {
                assert!(baseline.0.is_err());
            }
            if src.contains("@warn") {
                assert_eq!(baseline.1.len(), 1);
            }
            for &mode in CANDIDATES {
                assert_eq!(baseline, run(mode, src), "{mode}");
            }
        }
    }
}
