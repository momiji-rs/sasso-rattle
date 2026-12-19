#[cfg(test)]
mod dispatch_checks {
    use super::*;
    use crate::ast::{Expr, Stmt};
    use crate::plan::Plan::*;

    fn parsed(expr: &str) -> Expr {
        let sheet = parser::parse(&format!("$result: {expr};")).unwrap();
        let Stmt::VarDecl(decl) = sheet.stmts.into_vec().pop().unwrap() else {
            panic!()
        };
        decl.value
    }

    #[test]
    fn classify_without_executing() {
        for (source, expected) in [
            ("$x + 1", Numeric),
            ("$x + 1px", Ordinary),
            ("$x == 1px", Leaf),
            ("m.type-of($x) == number", Type),
            ("type-of($x) == $t", Ordinary),
            ("m.has-key($x, k) == false", Predicate),
            ("has-key($x, k) == false", Ordinary),
            ("($x * 10) + m.get($data, k)", Product),
            ("($x * 10px) + m.get($data, k)", Ordinary),
            ("c.channel($a, red) > c.channel($b, red)", Channel),
            ("$x and $y", Ordinary),
            ("$x + unknown()", Ordinary),
        ] {
            let Expr::Binary { plan, .. } = parsed(source) else {
                panic!("{source}")
            };
            assert!(plan == expected, "{source}");
        }
    }

    #[test]
    fn pair_requires_same_operands() {
        for (source, expected) in [
            ("if(map-has-key($m, k), map-get($m, 'k'), 0)", true),
            ("if(map-has-key($m, k), map-get($m, j), 0)", false),
            ("if(map-has-key($m, k), map-get($n, k), 0)", false),
            ("if(map-has-key($m, $k), map-get($m, $k), 0)", false),
            ("other(map-has-key($m, k), map-get($m, k), 0)", false),
        ] {
            let Expr::Func(call) = parsed(source) else {
                panic!("{source}")
            };
            assert_eq!(call.args[0].paired, expected, "{source}");
        }
    }
}
