// Record the syntax at each dynamic visit. Formatting never evaluates operands.
use super::*;

fn operator(op: BinOp) -> &'static str {
    use BinOp::*;
    match op {
        Add => "+",
        Sub => "-",
        Mul => "*",
        Mod => "%",
        Eq => "==",
        Neq => "!=",
        Lt => "<",
        Gt => ">",
        Le => "<=",
        Ge => ">=",
        And => "and",
        Or => "or",
        SingleEq => "=",
    }
}

fn label(e: &Expr) -> &str {
    match e {
        Expr::Var { .. } => "$",
        Expr::NsVar(_) => "ns",
        Expr::Number(_, u) if u.is_empty() => "num",
        Expr::Number(..) => "unit",
        Expr::Binary { op, .. } => operator(*op),
        Expr::Func(f) => &f.name,
        Expr::Ident(Template::Lit(_)) => "id",
        Expr::QuotedString(Template::Lit(_)) => "str",
        Expr::Ident(_) | Expr::QuotedString(_) | Expr::Interp(_) => "interp",
        Expr::Bool(true) => "true",
        Expr::Bool(false) => "false",
        Expr::Null => "null",
        Expr::Paren(_) => "paren",
        Expr::List { .. } => "list",
        Expr::Color(_) => "color",
        Expr::Unary { .. } => "unary",
        Expr::Div { .. } => "div-op",
        _ => "other",
    }
}
fn child(e: &Expr) -> &str {
    if let Expr::Paren(x) = e {
        label(x)
    } else {
        label(e)
    }
}
pub(super) fn observe(e: &Expr) {
    let _pause = crate::arena::pause();
    match e {
        Expr::Binary { op, lhs, rhs, .. } => {
            crate::probe(
                "binary",
                &format!("{}:{}:{}", child(lhs), operator(*op), child(rhs)),
                0,
            );
        }
        Expr::Func(f) => {
            let args = f
                .args
                .iter()
                .take(6)
                .map(|a| child(&a.value))
                .collect::<Vec<_>>()
                .join(",");
            crate::probe(
                if f.module.is_some() { "module" } else { "bare" },
                &format!("{}({})", f.name, args),
                f.args.len(),
            );
        }
        _ => crate::probe("leaf", label(e), 0),
    }
}
