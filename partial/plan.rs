use super::*;
use std::cell::{Cell, OnceCell};

thread_local! {
    static MODE: Cell<u8> = const { Cell::new(0) };
    static AUDIT: Cell<bool> = const { Cell::new(false) };
}

pub(crate) fn configure(mode: &str) {
    AUDIT.set(mode.starts_with("audit-"));
    MODE.set(
        match mode.trim_start_matches("audit-").trim_end_matches("-c") {
            "base" => 0,
            "literal" => 3,
            "binary" => 1 | 4,
            "calls" => 2 | 4,
            "all" => 3 | 4,
            "adaptive" => 3 | 4 | 8,
            _ => panic!("unknown partial mode"),
        },
    );
}

pub(crate) struct Operands {
    pub(crate) items: [Expr; 2],
    pub(crate) slot: Slot,
}

impl Operands {
    pub(crate) fn new(items: [Expr; 2]) -> Self {
        Self {
            items,
            slot: Slot::default(),
        }
    }
}

#[derive(Default)]
pub(crate) struct Slot {
    plan: OnceCell<Option<Box<Plan>>>,
    misses: Cell<u8>,
}

#[derive(Default)]
struct Dependencies {
    vars: Vec<(Box<str>, Value)>,
    modules: Vec<(String, &'static str)>,
    nodes: usize,
}

struct Plan {
    deps: Dependencies,
    value: Value,
}

fn note(e: &Expr, event: &str) {
    if AUDIT.get() {
        let name = match e {
            Expr::Func(f) => f.name.as_str(),
            Expr::Binary {
                op: BinOp::And | BinOp::Or,
                ..
            } => "logic",
            Expr::Binary {
                op: BinOp::Eq | BinOp::Neq | BinOp::Lt | BinOp::Le | BinOp::Gt | BinOp::Ge,
                ..
            } => "comparison",
            _ => "arithmetic",
        };
        crate::probe(event, name, 0);
    }
}

// Sass equality deliberately ignores lexical details and uses fuzzy numeric
// comparisons. For reuse require identical scalar representation, or the
// same immutable backing allocation held alive by the snapshot.
fn identical(a: &Value, b: &Value) -> bool {
    match (a, b) {
        (Value::Null, Value::Null) => true,
        (Value::Bool(x), Value::Bool(y)) => x == y,
        (Value::Str(x), Value::Str(y)) => x.quoted == y.quoted && x.text == y.text,
        (Value::Number(x), Value::Number(y)) => {
            x.value.to_bits() == y.value.to_bits()
                && !x.has_complex_units()
                && !y.has_complex_units()
                && x.is_unitless() == y.is_unitless()
                && x.unit() == y.unit()
        }
        (Value::Color(x), Value::Color(y)) => Rc::ptr_eq(x, y),
        (Value::Map(x), Value::Map(y)) => Rc::ptr_eq(&x.entries, &y.entries),
        (Value::List(x), Value::List(y)) => {
            x.keywords.is_none()
                && y.keywords.is_none()
                && x.sep == y.sep
                && x.bracketed == y.bracketed
                && Rc::ptr_eq(&x.items, &y.items)
        }
        _ => false,
    }
}

impl Dependencies {
    fn inspect(&mut self, ev: &Evaluator<'_>, expr: &Expr, mode: u8, depth: u8) -> Option<()> {
        if depth > 16 || self.nodes >= 64 || crate::stack::check().is_err() {
            return None;
        }
        self.nodes += 1;
        match expr {
            Expr::Number(..) | Expr::Bool(_) | Expr::Null | Expr::Color(_) => {}
            Expr::Ident(t) | Expr::QuotedString(t) if t.as_plain().is_some() => {}
            Expr::Var { name, .. } if mode & 4 != 0 => {
                if self.vars.iter().any(|(key, _)| key == name) {
                    return Some(());
                }
                if self.vars.len() == 4 {
                    return None;
                }
                let v = ev.lookup(name)?;
                if !identical(&v, &v) {
                    return None;
                }
                self.vars.push((name.clone(), v));
            }
            Expr::Paren(child) | Expr::Unary { operand: child, .. } => {
                self.inspect(ev, child, mode, depth + 1)?;
            }
            Expr::Binary { operands, .. } if mode & 1 != 0 => {
                // Inspect syntax only. Even an unselected operand must be
                // admissible. No call or arithmetic is performed here.
                for child in &operands.items {
                    self.inspect(ev, child, mode, depth + 1)?;
                }
            }
            Expr::Func(f) if mode & 2 != 0 => {
                let ns = f.module.as_ref()?;
                if ev.used_user_modules.contains_key(ns) {
                    return None;
                }
                let &module = ev.used_modules.get(ns)?;
                match (module, f.name.as_str()) {
                    (
                        "math",
                        "div" | "pow" | "abs" | "ceil" | "floor" | "sqrt" | "acos" | "round"
                        | "max" | "min",
                    )
                    | ("map", "get" | "has-key")
                    | ("list", "nth" | "length" | "index")
                    | ("string", "slice" | "length" | "index")
                    | ("meta", "type-of")
                    | ("color", "channel") => {}
                    _ => return None,
                }
                if !self.modules.iter().any(|(key, _)| key == ns) {
                    self.modules.push((ns.clone(), module));
                }
                for arg in &*f.args {
                    if arg.splat {
                        return None;
                    }
                    self.inspect(ev, &arg.value, mode, depth + 1)?;
                }
            }
            _ => return None,
        }
        Some(())
    }

    fn valid(&self, ev: &Evaluator<'_>) -> bool {
        self.vars.iter().all(|(name, expected)| {
            for frame in ev.scopes.iter().rev() {
                if let Some(actual) = frame.borrow().get(name.as_ref()) {
                    return identical(actual, expected);
                }
            }
            false
        }) && self.modules.iter().all(|(ns, module)| {
            !ev.used_user_modules.contains_key(ns) && ev.used_modules.get(ns) == Some(module)
        })
    }
}

impl Evaluator<'_> {
    pub(super) fn partial(&self, e: &Expr) -> bool {
        if !Loop::active() {
            return false;
        }
        let mode = MODE.get();
        match e {
            Expr::Func(f) => mode & 2 != 0 && f.module.is_some(),
            Expr::Binary { operands, .. } if mode & 1 != 0 => {
                // Existing unitless leaf evaluation is already cheap.
                !operands
                    .items
                    .iter()
                    .all(|x| matches!(x, Expr::Number(..) | Expr::Var { .. }))
            }
            _ => false,
        }
    }

    #[inline(never)]
    pub(super) fn eval_partial(&mut self, expr: &Expr) -> Result<Value, Error> {
        if self.in_plain_css || self.in_supports_declaration || self.options.source_map {
            return self.eval_expr_inner(expr);
        }
        let slot = match expr {
            Expr::Func(f) => &f.slot,
            Expr::Binary { operands, .. } => &operands.slot,
            _ => unreachable!(),
        };
        let mode = MODE.get();
        if let Some(plan) = slot.plan.get() {
            if let Some(p) = plan {
                if mode & 8 == 0 || slot.misses.get() < 2 {
                    if p.deps.valid(self) {
                        crate::stack::check()?;
                        note(expr, "hit");
                        return Ok(p.value.clone());
                    }
                    note(expr, "miss");
                    if mode & 8 != 0 {
                        slot.misses.set(slot.misses.get() + 1);
                    }
                }
            }
            return self.eval_expr_inner(expr);
        }
        // First use follows the ordinary evaluator, including error handling
        // and short circuiting. Never memoize an error or evaluate a dead arm.
        let result = self.eval_expr_inner(expr)?;
        slot.plan.get_or_init(|| {
            let mut deps = Dependencies::default();
            if deps.inspect(self, expr, mode, 0).is_none() {
                note(expr, "reject");
                return None;
            }
            note(
                expr,
                if deps.vars.is_empty() {
                    "fixed"
                } else {
                    "guarded"
                },
            );
            Some(Box::new(Plan {
                deps,
                value: result.clone(),
            }))
        });
        Ok(result)
    }
}
