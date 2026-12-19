// Compile one pure, unitless @while region in a function. The register
// file doubles as a transaction. Only a completed region writes back.
use super::*;

type Reg = u8;

enum Op {
    Calc(Reg, BinOp, Reg, Reg),
    Move(Reg, Reg),
    Unless(Reg, usize),
    Jump(usize),
}

#[derive(Default)]
struct Machine<'s> {
    code: Vec<Op>,
    values: Vec<f64>,
    // None identifies scratch variables local to the outermost loop.
    vars: Vec<(&'s str, Reg, Option<usize>)>,
}

impl<'s> Machine<'s> {
    fn reg(&mut self, value: f64) -> Option<Reg> {
        let index = Reg::try_from(self.values.len()).ok()?;
        self.values.push(value);
        Some(index)
    }

    fn resolve(&mut self, ev: &Evaluator<'_>, name: &'s str, declare: bool) -> Option<Reg> {
        if let Some((_, id, _)) = self.vars.iter().find(|v| v.0 == name) {
            return Some(*id);
        }
        for (i, scope) in ev.scopes.iter().enumerate().rev() {
            if let Some(value) = scope.borrow().get(name) {
                let Value::Number(n) = value else { return None };
                if i == 0 || !n.is_unitless() {
                    return None;
                }
                let id = self.reg(n.value)?;
                self.vars.push((name, id, Some(i)));
                return Some(id);
            }
        }
        if !declare {
            return None;
        }
        let id = self.reg(0.0)?;
        self.vars.push((name, id, None));
        Some(id)
    }

    // Only arithmetic can feed stores. Predicates are pure comparisons
    // and conjunctions, so evaluating both sides has no visible effects.
    fn expr(&mut self, ev: &Evaluator<'_>, e: &'s Expr, predicate: bool, depth: u8) -> Option<Reg> {
        self.check(depth)?;
        match e {
            Expr::Number(v, u) if !predicate && u.is_empty() => self.reg(*v),
            Expr::Var { name, .. } if !predicate => self.resolve(ev, name, false),
            Expr::Paren(inner) => self.expr(ev, inner, predicate, depth + 1),
            Expr::Binary { op, lhs, rhs, .. } => {
                let test_children = match op {
                    BinOp::And if predicate => true,
                    BinOp::Lt | BinOp::Gt | BinOp::Le | BinOp::Ge if predicate => false,
                    BinOp::Add | BinOp::Sub | BinOp::Mul if !predicate => false,
                    _ => return None,
                };
                let a = self.expr(ev, lhs, test_children, depth + 1)?;
                let b = self.expr(ev, rhs, test_children, depth + 1)?;
                let dst = self.reg(0.0)?;
                self.code.push(Op::Calc(dst, *op, a, b));
                Some(dst)
            }
            _ => None,
        }
    }

    fn check(&self, depth: u8) -> Option<()> {
        (depth < 32 && self.code.len() < 512 && crate::stack::check().is_ok()).then_some(())
    }

    fn block(
        &mut self,
        ev: &Evaluator<'_>,
        cond: &'s Expr,
        body: &'s [Stmt],
        repeat: bool,
        depth: u8,
    ) -> Option<()> {
        self.check(depth)?;
        let start = self.code.len();
        let test = self.expr(ev, cond, true, depth + 1)?;
        let exit = self.code.len();
        self.code.push(Op::Unless(test, 0));
        for stmt in body {
            self.check(depth)?;
            match stmt {
                Stmt::Comment(..) => {}
                Stmt::VarDecl(v) if v.namespace.is_none() && !v.is_default && !v.is_global => {
                    let src = self.expr(ev, &v.value, false, depth + 1)?;
                    // Only unconditional assignments in the outer loop
                    // can introduce scratch names. Their RHS ran first.
                    let dst = self.resolve(ev, &v.name, depth == 0)?;
                    self.code.push(Op::Move(dst, src));
                }
                Stmt::While { cond, body } => self.block(ev, cond, body, true, depth + 1)?,
                Stmt::If(branches) if branches.len() == 1 => {
                    let b = &branches[0];
                    self.block(ev, b.cond.as_ref()?, &b.body, false, depth + 1)?;
                }
                _ => return None,
            }
        }
        if repeat {
            self.code.push(Op::Jump(start));
        }
        self.code[exit] = Op::Unless(test, self.code.len());
        Some(())
    }

    fn run(&mut self) -> Option<usize> {
        let mut pc = 0;
        let r = &mut self.values;
        // Every completed iteration takes at least one opcode. Fall
        // back before any loop can hit the interpreter's 100k guard.
        for steps in 0..100_000 {
            match self.code.get(pc) {
                None => return Some(steps),
                Some(&Op::Jump(to)) => {
                    pc = to;
                    continue;
                }
                Some(&Op::Unless(test, to)) if r[test as usize] == 0.0 => {
                    pc = to;
                    continue;
                }
                Some(&Op::Unless(..)) => {}
                Some(&Op::Move(dst, src)) => r[dst as usize] = r[src as usize],
                Some(&Op::Calc(dst, op, a, b)) => {
                    let (x, y) = (r[a as usize], r[b as usize]);
                    r[dst as usize] = match op {
                        BinOp::Add => x + y,
                        BinOp::Sub => x - y,
                        BinOp::Mul => x * y,
                        BinOp::Lt => f64::from(x < y),
                        BinOp::Gt => f64::from(x > y),
                        BinOp::Le => f64::from(x <= y),
                        BinOp::Ge => f64::from(x >= y),
                        BinOp::And => f64::from(x != 0.0 && y != 0.0),
                        _ => unreachable!(),
                    };
                }
            }
            pc += 1;
        }
        None
    }
}

pub(super) fn attempt(ev: &Evaluator<'_>, cond: &Expr, body: &[Stmt]) -> Option<()> {
    #[cfg(vm_counts)]
    crate::bump(0);
    if ev.options.source_map {
        return None;
    }
    let mut machine = Machine::default();
    machine.block(ev, cond, body, true, 0)?;
    #[cfg(vm_counts)]
    crate::bump(1);
    let _steps = machine.run()?;
    #[cfg(vm_counts)]
    {
        crate::bump(2);
        crate::COUNTS[3].fetch_add(_steps, std::sync::atomic::Ordering::Relaxed);
    }
    for (name, id, scope) in machine.vars {
        if let Some(i) = scope {
            let mut frame = ev.scopes[i].borrow_mut();
            *frame.get_mut(name).unwrap() =
                Value::Number(Number::unitless(machine.values[id as usize]));
        }
    }
    Some(())
}
