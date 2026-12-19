// One lazy postfix program per reused binary expression. The left operand
// already lives in a Box, so adding the cache here leaves Expr at 32 bytes.
use super::*;
use std::cell::{Cell, OnceCell};

pub(crate) struct Left {
    expr: Expr,
    seen: Cell<bool>,
    cache: OnceCell<Option<Program>>,
}

impl std::ops::Deref for Left {
    type Target = Expr;
    fn deref(&self) -> &Expr {
        &self.expr
    }
}

impl Left {
    pub(crate) fn new(expr: Expr) -> Self {
        Self {
            expr,
            seen: Cell::new(false),
            cache: OnceCell::new(),
        }
    }

    pub(super) fn program(&self, root: &Expr) -> Option<&Program> {
        if !self.seen.replace(true) {
            return None;
        }
        self.cache
            .get_or_init(|| {
                let mut code = Vec::new();
                lower(root, &mut code, 0)?;
                Some(Program {
                    code,
                    stack: RefCell::default(),
                })
            })
            .as_ref()
    }
}

enum Op {
    Number(f64, Rc<str>),
    Load(Box<str>, Pos, slots::Hint),
    Binary(BinOp, Pos),
    Paren,
}

pub(super) struct Program {
    code: Vec<Op>,
    stack: RefCell<Vec<Value>>,
}

// Bound speculative work on cold and unsupported trees. No Sass evaluation
// happens during lowering, so rejection can always resume at the root.
fn lower(expr: &Expr, out: &mut Vec<Op>, depth: u8) -> Option<()> {
    if depth >= 24 || out.len() >= 96 || crate::stack::check().is_err() {
        return None;
    }
    let op = match expr {
        Expr::Number(n, unit) => Op::Number(*n, unit.clone()),
        Expr::Var { name, pos, hint } => Op::Load(name.clone(), *pos, hint.clone()),
        Expr::Binary { op, lhs, rhs, pos } if !matches!(op, BinOp::And | BinOp::Or) => {
            lower(lhs, out, depth + 1)?;
            lower(rhs, out, depth + 1)?;
            Op::Binary(*op, *pos)
        }
        Expr::Paren(e) => {
            lower(e, out, depth + 1)?;
            Op::Paren
        }
        _ => return None,
    };
    out.push(op);
    Some(())
}

impl Program {
    pub(super) fn run(&self, ev: &mut Evaluator<'_>) -> Result<Value, Error> {
        // Only leaf reads and native operators are allowed. A user call
        // could re-enter this same site while its stack is borrowed.
        let mut stack = self.stack.borrow_mut();
        stack.clear();
        #[cfg(vm_counts)]
        crate::bump(4);
        for op in &self.code {
            #[cfg(vm_counts)]
            crate::bump(5);
            let v = match op {
                Op::Number(n, unit) => Value::Number(Number::with_shared_unit(*n, unit)),
                Op::Load(name, pos, hint) => {
                    if let Some(v) = ev.lookup_hint(name, hint) {
                        v.without_slash()
                    } else if let Some(variable) = ev.star_variable(name, *pos)? {
                        variable.value(name, *pos)?.without_slash()
                    } else {
                        return Err(
                            Error::at("Undefined variable.", *pos).with_length(1 + name.len())
                        );
                    }
                }
                Op::Binary(op, pos) => {
                    let r = stack.pop().unwrap();
                    let l = stack.pop().unwrap();
                    eval_binary(*op, l.without_slash(), r.without_slash(), *pos)?
                }
                Op::Paren => stack.pop().unwrap().without_slash(),
            };
            stack.push(v);
        }
        debug_assert_eq!(stack.len(), 1);
        Ok(stack.pop().unwrap())
    }
}
