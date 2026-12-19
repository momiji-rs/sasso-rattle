// A closure-local plan for whole functions. Only register numbers and operation
// codes cross the profile boundary. Names, values and source positions stay here.
use super::*;
use std::cell::{Cell, OnceCell};

type Native = fn(&mut [f64], fn(f64, f64) -> bool) -> Option<f64>;
pub(super) type Slot = OnceCell<Option<Box<Plan>>>;
const MAX: usize = 96;

thread_local! {
    static MODE: Cell<u8> = const { Cell::new(0) };
    static AUDIT: Cell<bool> = const { Cell::new(false) };
}

pub(crate) fn configure(mode: &str) {
    AUDIT.set(mode.starts_with("audit-"));
    MODE.set(
        match mode.trim_start_matches("audit-").trim_end_matches("-c") {
            "base" => 0,
            "call" => 1,
            "leaf" => 2,
            _ => panic!("unknown mode"),
        },
    );
}

pub(super) struct Plan {
    seed: Vec<f64>,
    required: usize,
    arity: usize,
    colors: Vec<(usize, u8)>,
    globals: Vec<(&'static str, Pos)>,
    kernel: Native,
}

#[derive(Clone, Copy)]
enum Local {
    Number(u8),
    EmptyUnit,
    ConstantMap,
}

#[derive(Default)]
struct Builder<'a> {
    seed: Vec<f64>,
    code: Vec<u32>,
    vars: Vec<(&'a str, Local)>,
    colors: Vec<(usize, u8)>,
    numeric: [bool; 8],
    globals: Vec<(&'static str, Pos)>,
}

impl<'a> Builder<'a> {
    fn reg(&mut self, x: f64) -> Option<u8> {
        if self.seed.len() == MAX {
            return None;
        }
        self.seed.push(x);
        Some((self.seed.len() - 1) as u8)
    }

    fn op(&mut self, op: u8, dst: u8, a: u8, b: u8) {
        self.code.push(u32::from_le_bytes([op, dst, a, b]));
    }

    fn calc(&mut self, op: u8, a: u8, b: u8) -> Option<u8> {
        let dst = self.reg(0.0)?;
        self.op(op, dst, a, b);
        Some(dst)
    }

    fn local(&self, name: &str) -> Option<Local> {
        self.vars
            .iter()
            .rev()
            .find(|(k, _)| *k == name)
            .map(|v| v.1)
    }

    fn expr(&mut self, f: &'a UserCallable, e: &'a Expr, pred: bool, depth: u8) -> Option<u8> {
        if depth > 24 || self.code.len() > 384 || crate::stack::check().is_err() {
            return None;
        }
        match e {
            Expr::Paren(v) => self.expr(f, v, pred, depth + 1),
            Expr::Var { name, .. } if !pred => {
                let Local::Number(id) = self.local(name)? else {
                    return None;
                };
                if let Some(flag) = self.numeric.get_mut(id as usize) {
                    *flag = true;
                }
                Some(id)
            }
            Expr::Number(n, u) if !pred && u.is_empty() => self.reg(*n),
            Expr::Unary {
                op: UnOp::Neg,
                operand,
            } if !pred => {
                let src = self.expr(f, operand, false, depth + 1)?;
                self.calc(19, src, 0)
            }
            Expr::Binary { op, lhs, rhs, .. } => {
                use BinOp::*;
                let (opcode, children) = match op {
                    Add if !pred => (1, false),
                    Sub if !pred => (2, false),
                    Mul if !pred => (3, false),
                    Lt if pred => (4, false),
                    Gt if pred => (5, false),
                    Le if pred => (6, false),
                    Ge if pred => (7, false),
                    And if pred => (8, true),
                    Or if pred => (18, true),
                    Eq if pred => (17, false),
                    Neq if pred => (24, false),
                    _ => return None,
                };
                let a = self.expr(f, lhs, children, depth + 1)?;
                let b = self.expr(f, rhs, children, depth + 1)?;
                self.calc(opcode, a, b)
            }
            Expr::Func(c) if !pred && c.args.iter().all(|a| !a.splat) => {
                let args = &*c.args;
                let env = &f.env_modules;
                let module = match &c.module {
                    Some(ns) if !env.used_user_modules.contains_key(ns) => {
                        *env.used_modules.get(ns)?
                    }
                    Some(_) => return None,
                    None => "",
                };
                match (module, c.name.as_str(), args) {
                    ("color", "channel", [a, b, space])
                        if a.name.is_none()
                            && b.name.is_none()
                            && space.name.as_deref() == Some("space") =>
                    {
                        let Expr::Ident(t) = &space.value else {
                            return None;
                        };
                        if t.as_plain()? != "rgb" {
                            return None;
                        }
                        let Expr::Var { name, .. } = &a.value else {
                            return None;
                        };
                        let Local::Number(slot) = self.local(name)? else {
                            return None;
                        };
                        let index = slot as usize;
                        if index >= f.def.params.params.len() {
                            return None;
                        }
                        let Expr::QuotedString(t) = &b.value else {
                            return None;
                        };
                        let channel = match t.as_plain()? {
                            "red" => 0,
                            "green" => 1,
                            "blue" => 2,
                            _ => return None,
                        };
                        let start =
                            if let Some((_, r)) = self.colors.iter().find(|(i, _)| *i == index) {
                                *r
                            } else {
                                let r = self.reg(0.0)?;
                                self.reg(0.0)?;
                                self.reg(0.0)?;
                                self.colors.push((index, r));
                                r
                            };
                        Some(start + channel)
                    }
                    _ if args.iter().any(|a| a.name.is_some()) => None,
                    ("math", "div", [a, b]) => {
                        let a = self.expr(f, &a.value, false, depth + 1)?;
                        let b = self.expr(f, &b.value, false, depth + 1)?;
                        self.calc(20, a, b)
                    }
                    ("", "abs", [a]) => {
                        self.globals.push(("abs", c.pos));
                        let a = self.expr(f, &a.value, false, depth + 1)?;
                        self.calc(16, a, 0)
                    }
                    ("", "if", [test, a, b]) => {
                        let test = self.expr(f, &test.value, true, depth + 1)?;
                        let dst = self.reg(0.0)?;
                        self.op(13, test, 0, 0);
                        let a = self.expr(f, &a.value, false, depth + 1)?;
                        self.op(9, dst, a, 0);
                        self.op(14, 0, 0, 0);
                        let b = self.expr(f, &b.value, false, depth + 1)?;
                        self.op(9, dst, b, 0);
                        self.op(12, 0, 0, 0);
                        Some(dst)
                    }
                    _ => None,
                }
            }
            _ => None,
        }
    }

    // A unitless region can discard a branch gated by two unequal unit
    // strings. Never touch its right operand or any code in the skipped arm.
    fn never(&self, e: &Expr) -> bool {
        let mut e = e;
        while let Expr::Paren(child) = e {
            e = child;
        }
        let Expr::Binary {
            op: BinOp::And,
            lhs,
            ..
        } = e
        else {
            return false;
        };
        let Expr::Binary {
            op: BinOp::Neq,
            lhs,
            rhs,
            ..
        } = lhs.as_ref()
        else {
            return false;
        };
        [lhs, rhs].iter().all(|expr| {
            matches!(expr.as_ref(), Expr::Var { name, .. } if matches!(self.local(name), Some(Local::EmptyUnit)))
        })
    }

    fn assign(&mut self, f: &'a UserCallable, v: &'a VarDecl, depth: u8) -> Option<()> {
        if v.is_global || v.is_default || v.namespace.is_some() {
            return None;
        }
        let old = self.local(&v.name);
        // Constant map construction may be skipped only for unique plain
        // string keys and literal numeric values. Any read bails out.
        if let Expr::Map(items) = &v.value {
            if old.is_some() || items.len() > 16 {
                return None;
            }
            let mut keys = Vec::new();
            for (k, val) in items.iter() {
                let Expr::QuotedString(t) = k else {
                    return None;
                };
                let key = t.as_plain()?;
                if keys.contains(&key) || !matches!(val, Expr::Number(..)) {
                    return None;
                }
                keys.push(key);
            }
            self.vars.push((&v.name, Local::ConstantMap));
            return Some(());
        }
        if let Expr::Func(c) = &v.value {
            if c.module.is_none() && c.name == "unit" {
                let [arg] = &*c.args else { return None };
                if old.is_some() || arg.splat || arg.name.is_some() {
                    return None;
                }
                self.expr(f, &arg.value, false, depth + 1)?;
                self.globals.push(("unit", c.pos));
                self.vars.push((&v.name, Local::EmptyUnit));
                return Some(());
            }
        }
        let src = self.expr(f, &v.value, false, depth + 1)?;
        let dst = match old {
            Some(Local::Number(r)) => {
                if let Some(flag) = self.numeric.get_mut(r as usize) {
                    *flag = true;
                }
                r
            }
            Some(_) => return None,
            None => {
                let r = self.reg(0.0)?;
                self.vars.push((&v.name, Local::Number(r)));
                r
            }
        };
        self.op(9, dst, src, 0);
        Some(())
    }

    fn block(&mut self, f: &'a UserCallable, body: &'a [Stmt], depth: u8) -> Option<()> {
        if depth > 20 || crate::stack::check().is_err() {
            return None;
        }
        let saved = self.vars.len();
        for stmt in body {
            if self.code.len() > 384 {
                return None;
            }
            match stmt {
                Stmt::Comment(..) => {}
                Stmt::Return(e) => {
                    let r = self.expr(f, e, false, depth + 1)?;
                    self.op(23, r, 0, 0);
                }
                Stmt::Error { .. } => self.op(15, 0, 0, 0),
                Stmt::VarDecl(v) => self.assign(f, v, depth)?,
                Stmt::If(branches) => {
                    let mut opened = 0;
                    for (i, b) in branches.iter().enumerate() {
                        if let Some(cond) = &b.cond {
                            if self.never(cond) {
                                continue;
                            }
                            if opened > 0 {
                                self.op(14, 0, 0, 0);
                            }
                            let test = self.expr(f, cond, true, depth + 1)?;
                            self.op(13, test, 0, 0);
                            opened += 1;
                        } else if opened > 0 {
                            self.op(14, 0, 0, 0);
                        }
                        if i > 16 {
                            return None;
                        }
                        self.block(f, &b.body, depth + 1)?;
                    }
                    for _ in 0..opened {
                        self.op(12, 0, 0, 0);
                    }
                }
                Stmt::While { cond, body, .. } => {
                    self.op(10, 0, 0, 0);
                    let test = self.expr(f, cond, true, depth + 1)?;
                    self.op(11, test, 0, 0);
                    self.block(f, body, depth + 1)?;
                    self.op(12, 0, 0, 0);
                }
                Stmt::For(loop_)
                    if loop_.inclusive
                        && matches!(&loop_.from,Expr::Number(1.0,u) if u.is_empty()) =>
                {
                    let end = self.expr(f, &loop_.to, false, depth + 1)?;
                    let reg = self.reg(0.0)?;
                    self.op(21, reg, end, 0);
                    self.vars.push((&loop_.var, Local::Number(reg)));
                    self.block(f, &loop_.body, depth + 1)?;
                    self.vars.pop();
                    self.op(12, 0, 0, 0);
                }
                _ => return None,
            }
        }
        self.vars.truncate(saved);
        Some(())
    }
}

fn plan(f: &UserCallable) -> Option<Box<Plan>> {
    let params = &f.def.params;
    if f.env.len() != 1
        || params.rest.is_some()
        || params.params.is_empty()
        || params.params.len() > 8
    {
        return None;
    }
    let mut b = Builder::default();
    let mut required = 0;
    for (i, p) in params.params.iter().enumerate() {
        if b.local(&p.name).is_some() {
            return None;
        }
        let default = match &p.default {
            None => {
                required = i + 1;
                0.0
            }
            Some(Expr::Number(n, u)) if u.is_empty() => *n,
            _ => return None,
        };
        let r = b.reg(default)?;
        b.vars.push((&p.name, Local::Number(r)));
    }
    b.block(f, &f.def.body, 0)?;
    if b.colors.iter().any(|(i, _)| b.numeric[*i]) || !b.code.iter().any(|w| *w as u8 == 23) {
        return None;
    }
    if !b.globals.is_empty()
        && (!f.env_modules.star_modules.is_empty() || !f.env_modules.star_user_modules.is_empty())
    {
        return None;
    }
    b.code.insert(0, b.seed.len() as u32);
    #[cfg(profile_function)]
    let kernel: Native = {
        eprintln!("FUNCTION_IR {:?}", b.code);
        |_, _| None
    };
    #[cfg(not(profile_function))]
    let kernel = functions::lookup(&b.code)?;
    Some(Box::new(Plan {
        seed: b.seed,
        required,
        arity: params.params.len(),
        colors: b.colors,
        globals: b.globals,
        kernel,
    }))
}

fn seen(ev: &Evaluator<'_>, f: &UserCallable, name: &str, pos: Pos) -> bool {
    use std::hash::Hasher;
    // Read the existing diagnostic memo without registering a probe. The
    // original evaluator must be the one to emit each first warning.
    let Some(&id) = ev.dep_url_ids.get(&f.origin.diag_url) else {
        return false;
    };
    let mut h = crate::fxhash::FxHasher::default();
    h.write(name.as_bytes());
    h.write_u8(0);
    ev.call_dep_memo
        .get(&(id, pos.line, pos.col, h.finish()))
        .is_some_and(|p| p.name == name && p.module.is_none())
}

fn execute(ev: &Evaluator<'_>, f: &UserCallable, p: &Plan, args: &[Value]) -> Option<Value> {
    if args.len() < p.required || args.len() > p.arity {
        return None;
    }
    let mut r = [0.0; MAX];
    r[..p.seed.len()].copy_from_slice(&p.seed);
    for (i, arg) in args.iter().enumerate() {
        if p.colors.iter().any(|(index, _)| *index == i) {
            continue;
        }
        let Value::Number(n) = arg else { return None };
        if !n.is_unitless() {
            return None;
        }
        r[i] = n.value;
    }
    for &(index, reg) in &p.colors {
        use crate::builtins::{convert_modern, legacy_to_modern};
        let Value::Color(c) = args.get(index)? else {
            return None;
        };
        let color = convert_modern(&legacy_to_modern(c), crate::value::ColorSpace::Rgb);
        for (i, v) in color.channels.iter().enumerate() {
            r[reg as usize + i] = v.unwrap_or(0.0);
        }
    }
    for &(name, pos) in &p.globals {
        if f.env_fns
            .iter()
            .flatten()
            .any(|frame| frame.borrow().contains_key(name))
            || (ev.diag_enabled()
                && crate::builtins::global_builtin_replacement(name).is_some()
                && !seen(ev, f, name, pos))
        {
            return None;
        }
    }
    let n = (p.kernel)(&mut r[..p.seed.len()], crate::value::fuzzy_eq)?;
    Some(Value::Number(Number::unitless(n)))
}

fn allowed(ev: &Evaluator<'_>) -> bool {
    !ev.options.source_map
        && !ev.in_plain_css
        && !ev.in_supports_declaration
        && ev.options.functions.is_empty()
}

// Try only effect-free numeric leaves before creating an argument vector.
// Complex expressions still evaluate once, in order, in the caller.
pub(super) fn leaf(ev: &Evaluator<'_>, f: &UserCallable, args: &[CallArg]) -> Option<Value> {
    if MODE.get() != 2 || args.len() > 8 || !allowed(ev) {
        return None;
    }
    let p = f.special.get_or_init(|| plan(f)).as_deref()?;
    if !p.colors.is_empty() {
        return None;
    }
    let mut values: [Value; 8] = std::array::from_fn(|_| Value::Null);
    for (i, arg) in args.iter().enumerate() {
        if arg.name.is_some() || arg.splat {
            return None;
        }
        values[i] = match &arg.value {
            Expr::Number(n, u) if u.is_empty() => Value::Number(Number::unitless(*n)),
            Expr::Var { name, .. } => ev.lookup(name)?,
            _ => return None,
        };
    }
    let v = execute(ev, f, p, &values[..args.len()])?;
    if AUDIT.get() {
        crate::probe("leaf", &f.def.name, args.len());
    }
    Some(v)
}

pub(super) fn call(ev: &Evaluator<'_>, f: &UserCallable, args: &EvaledArgs) -> Option<Value> {
    if AUDIT.get() {
        crate::probe("body", &f.def.name, args.0.len());
    }
    if MODE.get() == 0 || !args.1.is_empty() || !allowed(ev) {
        return None;
    }
    let p = f.special.get_or_init(|| plan(f)).as_deref()?;
    let v = execute(ev, f, p, &args.0);
    if AUDIT.get() {
        crate::probe(
            if v.is_some() { "call" } else { "fallback" },
            &f.def.name,
            args.0.len(),
        );
    }
    v
}
