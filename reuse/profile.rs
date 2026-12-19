// Instrumentation only. Snapshots are owned by this evaluator.
use super::*;

pub(super) type Sites = std::collections::HashMap<(usize, String), Vec<Vec<Value>>>;

fn inputs(ev: &Evaluator<'_>, e: &Expr, vars: &mut Vec<Value>, depth: u8) -> Option<()> {
    if depth >= 12 || vars.len() >= 8 || crate::stack::check().is_err() {
        return None;
    }
    let mut child = |x: &Expr| inputs(ev, x, vars, depth + 1);
    match e {
        Expr::Number(..) | Expr::Color(_) | Expr::Null | Expr::Bool(_) => {}
        Expr::Ident(t) | Expr::QuotedString(t) if t.as_plain().is_some() => {}
        Expr::Var { name, .. } => {
            let v = ev.lookup(name)?.without_slash();
            if !identical(&v, &v) {
                return None;
            }
            vars.push(v);
        }
        Expr::Binary { lhs, rhs, .. } | Expr::Div { lhs, rhs, .. } => {
            child(lhs)?;
            child(rhs)?;
        }
        Expr::Paren(x) | Expr::Unary { operand: x, .. } | Expr::Interp(x) => child(x)?,
        Expr::Func(f) if depth == 0 => {
            for a in &f.args {
                child(&a.value)?;
            }
        }
        _ => return None,
    }
    Some(())
}

pub(super) fn visit(ev: &mut Evaluator<'_>, e: &Expr) {
    let (addr, kind) = match e {
        Expr::Var { name, .. } => (name.as_ptr() as usize, "variable"),
        Expr::Binary { lhs, .. } => (lhs.as_ref() as *const Expr as usize, "binary"),
        Expr::Func(f) => (f.as_ref() as *const _ as usize, f.name.as_str()),
        Expr::Interp(x) => (x.as_ref() as *const Expr as usize, "interpolation"),
        _ => {
            crate::probe("visit", "other", 0);
            return;
        }
    };
    crate::probe("visit", kind, 0);
    let mut values = Vec::new();
    let known = inputs(ev, e, &mut values, 0).is_some();
    let sites = &mut ev.sites;
    let history = sites.entry((addr, kind.to_string())).or_insert_with(|| {
        crate::probe("site", kind, 0);
        Vec::new()
    });
    if !known {
        return;
    }
    crate::probe("known", kind, 0);
    if let Some(index) = history.iter().position(|old| {
        old.len() == values.len() && old.iter().zip(&values).all(|(x, y)| identical(x, y))
    }) {
        crate::probe(if index == 0 { "same" } else { "recent" }, kind, 0);
        history.remove(index);
    }
    history.insert(0, values);
    history.truncate(8);
}
