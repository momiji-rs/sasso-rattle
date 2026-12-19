// Prototype for a narrow, side-effect-free function body. Bail out without
// touching any Sass environment, so the regular evaluator can retry it.
use super::{BinOp, Evaluator, Expr, Number, Stmt, Value};
use crate::ast::VarDecl;

#[derive(Clone, Copy)]
enum Arg {
    Acc,
    Index,
    Const(i32),
    Temp,
    Slot(usize),
}

#[derive(Clone, Copy)]
struct Op(BinOp, Arg, Arg);

#[derive(Default)]
struct Block {
    ops: Vec<Op>,
}

fn exact(n: f64) -> Option<i32> {
    let i = n as i32;
    ((i as f64).to_bits() == n.to_bits()).then_some(i)
}

struct Env<'a, 'b> {
    evaluator: &'a Evaluator<'b>,
    acc: &'a str,
    index: &'a str,
    temp: Option<&'a str>,
}

impl Env<'_, '_> {
    fn constant(&self, e: &Expr) -> Option<i32> {
        match e {
            Expr::Number(n, unit) if unit.is_empty() => exact(*n),
            Expr::Var { name, .. } => match self.evaluator.lookup(name) {
                Some(Value::Number(n)) if n.is_unitless() => exact(n.value),
                _ => None,
            },
            _ => None,
        }
    }
}

impl Block {
    fn lower(&mut self, e: &Expr, env: &Env<'_, '_>, depth: usize) -> Option<Arg> {
        if depth > 8 {
            return None;
        }
        match e {
            Expr::Var { name, .. } if &**name == env.acc => Some(Arg::Acc),
            Expr::Var { name, .. } if &**name == env.index => Some(Arg::Index),
            Expr::Var { name, .. } if Some(&**name) == env.temp => Some(Arg::Temp),
            Expr::Paren(inner) => self.lower(inner, env, depth + 1),
            Expr::Binary { op, lhs, rhs, .. } => {
                if !matches!(op, BinOp::Add | BinOp::Sub | BinOp::Mul | BinOp::Mod) {
                    return None;
                }
                let a = self.lower(lhs, env, depth + 1)?;
                let b = self.lower(rhs, env, depth + 1)?;
                let slot = self.ops.len();
                if slot >= 16 {
                    return None;
                }
                self.ops.push(Op(*op, a, b));
                Some(Arg::Slot(slot))
            }
            _ => env.constant(e).map(Arg::Const),
        }
    }

    fn run(&self, result: Arg, acc: i32, index: i32, temp: i32) -> Option<i32> {
        let mut slots = [0; 16];
        let read = |r, values: &[i32; 16]| match r {
            Arg::Acc => acc,
            Arg::Index => index,
            Arg::Temp => temp,
            Arg::Const(c) => c,
            Arg::Slot(i) => values[i],
        };
        for (i, &Op(op, a, b)) in self.ops.iter().enumerate() {
            let (x, y) = (read(a, &slots), read(b, &slots));
            slots[i] = match op {
                BinOp::Add => x.checked_add(y)?,
                BinOp::Sub => x.checked_sub(y)?,
                BinOp::Mul if !(x == 0 && y < 0 || y == 0 && x < 0) => x.checked_mul(y)?,
                BinOp::Mod if x >= 0 && y > 0 => x % y,
                _ => return None,
            };
        }
        Some(read(result, &slots))
    }
}

fn plain(v: &VarDecl) -> bool {
    !v.is_default && !v.is_global && v.namespace.is_none()
}

fn write(block: &[Stmt], env: &Env<'_, '_>) -> Option<(Block, Arg)> {
    let [Stmt::VarDecl(v)] = block else {
        return None;
    };
    if !plain(v) || v.name != env.acc {
        return None;
    }
    let mut code = Block::default();
    let arg = code.lower(&v.value, env, 0)?;
    Some((code, arg))
}

pub(super) fn try_fold(ev: &Evaluator<'_>, body: &[Stmt]) -> Option<Value> {
    let [Stmt::VarDecl(init), Stmt::For(f), Stmt::Return(Expr::Var { name, .. })] = body else {
        return None;
    };
    if !plain(init)
        || init.name != &**name
        || f.var == init.name
        || ev.lookup(&init.name).is_some()
        || ev.options.source_map
        || !ev.star_user_modules.is_empty()
        || !ev.star_modules.is_empty()
    {
        return None;
    }
    let mut env = Env {
        evaluator: ev,
        acc: &init.name,
        index: &f.var,
        temp: None,
    };
    let mut acc = env.constant(&init.value)?;
    let (start, end) = (env.constant(&f.from)?, env.constant(&f.to)?);
    // Let the normal path handle short or descending loops and resource limits.
    if !(8..=1_000_000).contains(&end.checked_sub(start)?) {
        return None;
    }
    let mut prefix = Block::default();
    let (temp, tail) = match &*f.body {
        [Stmt::VarDecl(v), tail]
            if plain(v)
                && v.name != init.name
                && v.name != f.var
                && ev.lookup(&v.name).is_none() =>
        {
            let rhs = prefix.lower(&v.value, &env, 0)?;
            env.temp = Some(&v.name);
            (rhs, tail)
        }
        [tail] => (Arg::Const(0), tail),
        _ => return None,
    };
    let mut cond = Block::default();
    let (yes, other) = match tail {
        Stmt::If(branches) => {
            let [a, b] = &**branches else { return None };
            if b.cond.is_some() {
                return None;
            }
            let Expr::Binary {
                op: BinOp::Eq,
                lhs,
                rhs,
                ..
            } = a.cond.as_ref()?
            else {
                return None;
            };
            let diff = cond.lower(lhs, &env, 0)?;
            let Arg::Const(0) = cond.lower(rhs, &env, 0)? else {
                return None;
            };
            (write(&a.body, &env)?, Some((diff, write(&b.body, &env)?)))
        }
        _ => (write(std::slice::from_ref(tail), &env)?, None),
    };
    let last = if f.inclusive { end } else { end - 1 };
    for i in start..=last {
        let t = prefix.run(temp, acc, i, 0)?;
        let step = match &other {
            Some((test, no)) if cond.run(*test, acc, i, t)? != 0 => no,
            _ => &yes,
        };
        acc = step.0.run(step.1, acc, i, t)?;
    }
    Some(Value::Number(Number::unitless(acc as f64)))
}
