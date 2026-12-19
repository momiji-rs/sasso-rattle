// Compiled into each test driver. Each comparison has the same AST layout.
#[cfg(test)]
mod partial_checks {
    use super::*;
    use std::cell::{Cell, RefCell};
    use std::rc::Rc;

    const INPUT: &str = r#"
        @use "sass:math";
        @use "sass:map";
        $data: (blue: 2px, other: 3px);
        @for $i from 1 through 6 {
          .v-#{$i} {
            y: map-get($data, blue);
            size: math.div(map.get($data, blue), 2);
            @if math.pow(3, 2) > 1 { a: $i; }
          }
        }"#;

    fn configure(mode: &str) {
        eval::registers::configure("native");
        eval::specialize::configure("leaf");
        eval::output::configure("pair");
        selector::configure("direct");
        super::candidate::configure(mode);
    }

    #[test]
    fn callbacks_and_warnings() {
        let run = |mode, override_builtin| {
            configure(mode);
            let warnings = Rc::new(RefCell::new(Vec::new()));
            let log = warnings.clone();
            let mut opts = Options::default()
                .with_url("loop.scss")
                .with_warn_handler(Rc::new(move |e| {
                    log.borrow_mut().push(e.formatted.to_owned());
                }));
            let calls = Rc::new(Cell::new(0));
            let total = calls.clone();
            if override_builtin {
                opts = opts.with_function(
                    "map-get($map, $key)",
                    Rc::new(move |_| {
                        total.set(total.get() + 1);
                        host_fn::serialize_one(&value::Value::Number(value::Number::unitless(
                            total.get() as f64,
                        )))
                    }),
                );
            }
            let css = compile(INPUT, &opts).unwrap();
            let warnings = warnings.take();
            assert!(!warnings.is_empty());
            (css, warnings, calls.get())
        };
        for host in [false, true] {
            let baseline = run("base", host);
            if host {
                assert_eq!(baseline.2, 6);
            }
            for &mode in super::CANDIDATES {
                assert_eq!(baseline, run(mode, host), "{mode}");
            }
        }
    }

    #[test]
    fn source_map_and_late_errors() {
        let run = |mode| {
            configure(mode);
            let opts = Options::default()
                .with_url("loop.scss")
                .with_warn_handler(Rc::new(|_| {}));
            let mapped = compile_with_source_map(INPUT, &opts).unwrap();
            let src = r#"
                @use "sass:list";
                $xs: (1, 2, 3);
                @for $i from 1 through 4 {
                  .a { y: list.nth($xs, $i); }
                }"#;
            let error = compile(src, &opts).unwrap_err();
            (
                mapped.css,
                mapped.source_map.to_json(),
                format!("{error:?}"),
            )
        };
        let baseline = run("base");
        for &mode in super::CANDIDATES {
            assert_eq!(baseline, run(mode), "{mode}");
        }
    }
}
