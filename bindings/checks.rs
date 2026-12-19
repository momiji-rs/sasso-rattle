#[cfg(test)]
mod binding_checks {
    use super::*;
    use std::rc::Rc;

    fn configure(mode: &str) {
        eval::registers::configure("native");
        eval::specialize::configure("leaf");
        eval::output::configure("pair");
        selector::configure("direct");
        candidate::configure(mode);
    }

    #[test]
    fn reentrant_variable_read() {
        let src = r#".a {
            $x: 777;
            @for $x from 1 through 3 {
                before: $x;
                host: nested();
                after: $x;
                $x: $x + 2;
                updated: $x;
            }
            original: $x;
        }"#;
        let run = |mode, nested| {
            configure(mode);
            let opts = Options::default().with_function(
                "nested()",
                Rc::new(move |_| {
                    match nested {
                        1 => {
                            compile(".b { $x: 123; n: $x; }", &Options::default()).unwrap();
                        }
                        2 => {
                            compile(
                                ".b { $x: 123; n: $x; bad: $undefined; }",
                                &Options::default(),
                            )
                            .unwrap_err();
                        }
                        _ => {}
                    }
                    host_fn::serialize_one(&value::Value::Number(value::Number::unitless(1.0)))
                }),
            );
            compile(src, &opts).unwrap()
        };
        let baseline = run("base", 0);
        for &mode in CANDIDATES {
            assert_eq!(baseline, run(mode, 1), "{mode}");
            assert_eq!(baseline, run(mode, 2), "{mode}");
        }
    }

    #[test]
    fn mapped_bindings_and_missing_names() {
        let run = |mode| {
            configure(mode);
            let opts = Options::default().with_url("scopes.scss");
            let src = r#"
            $g: 3;
            @mixin test($x, $y: $x + 1) {
              @for $i from 1 through 4 {
                $x: $x + $i;
                @each $x in $x, $y { value: $x + $g; }
                new: $x;
              }
            }
            .a { @include test(10); @include test(31); }
            "#;
            let mapped = compile_with_source_map(src, &opts).unwrap();
            let invalid =
                r#"@for $i from 1 through 3 { @if $i < 3 { $x: $i; } .a { value: $x; } }"#;
            let err = compile(invalid, &opts).unwrap_err();
            (mapped.css, mapped.source_map.to_json(), format!("{err:?}"))
        };
        let baseline = run("base");
        for &mode in CANDIDATES {
            assert_eq!(baseline, run(mode), "{mode}");
        }
    }
}
