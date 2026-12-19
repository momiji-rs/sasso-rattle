// All modes keep experiment 18's specializations. Probes are enabled only
// during separate audit runs.
use super::*;
use crate::ast::FuncCall;
use std::cell::Cell;

const DISPATCH: u8 = 1;
const BIND: u8 = 2;
const NAMES: u8 = 4;
const RATIO: u8 = 8;
const KEYS: u8 = 16;
thread_local! {
    static FLAGS: Cell<u8> = const { Cell::new(0) };
    static AUDIT: Cell<bool> = const { Cell::new(false) };
}

pub(crate) fn configure(mode: &str) {
    super::recipe::configure("reuse");
    AUDIT.set(mode.starts_with("audit-"));
    FLAGS.set(
        match mode.trim_start_matches("audit-").trim_end_matches("-c") {
            "base" => 0,
            "dispatch" => DISPATCH,
            "bind" => DISPATCH | BIND,
            "names" => NAMES,
            "ratio" => RATIO,
            "keys" => KEYS,
            "all" => DISPATCH | BIND | NAMES | RATIO | KEYS,
            _ => panic!("unknown intrinsic mode"),
        },
    );
}

fn note(op: &str) {
    if AUDIT.get() {
        crate::probe("intrinsic", op, 0);
    }
}

pub(super) fn mask(name: &str) -> u8 {
    match name {
        "map-get" => 1,
        "map-has-key" => 2,
        "type-of" => 4,
        "hsl" => 8,
        _ => 0,
    }
}

fn simple(args: &[CallArg]) -> bool {
    args.iter().all(|a| !a.splat && a.name.is_none())
}

fn hsl(args: &[Value], pos: Pos) -> Option<Value> {
    let [Value::Number(h), Value::Number(s), Value::Number(l)] = args else {
        return None;
    };
    if ![h, s, l]
        .iter()
        .all(|n| n.value.is_finite() && !n.has_complex_units())
        || !matches!(h.unit(), "" | "deg")
        || s.unit() != "%"
        || l.unit() != "%"
    {
        return None;
    }
    crate::builtins::numeric_hsl(args, pos).ok()
}

impl Evaluator<'_> {
    // A definition anywhere in this evaluator permanently disables the
    // negative test for its normalized name, even after a scope is popped.
    // Only the lexical search can be skipped. Star and host checks still run.
    pub(super) fn absent_function(&self, name: &str) -> bool {
        if FLAGS.get() & NAMES == 0 || self.options.source_map {
            return false;
        }
        let bit = mask(name);
        if bit != 0 && self.defined_intrinsics & bit == 0 {
            note(name);
            return true;
        }
        false
    }

    fn allows_intrinsics(&self) -> bool {
        !self.in_plain_css && !self.in_supports_declaration && !self.options.source_map
    }

    fn read_intrinsic(&self, arg: &CallArg) -> Option<Value> {
        match &arg.value {
            Expr::Var { name, .. } => self.lookup(name).map(Value::without_slash),
            _ => None,
        }
    }

    // Entered after user, host and star resolution and argument evaluation.
    pub(super) fn dispatched_hsl(&self, args: &[Value], pos: Pos) -> Option<Value> {
        if FLAGS.get() & DISPATCH == 0 || !self.allows_intrinsics() {
            return None;
        }
        let result = hsl(args, pos)?;
        note("dispatch");
        Some(result)
    }

    // Only bare lexical reads can be retried on a miss.
    pub(super) fn bound_hsl(&self, call: &FuncCall) -> Option<Value> {
        if FLAGS.get() & BIND == 0
            || !self.allows_intrinsics()
            || !self.options.functions.is_empty()
            || !simple(&call.args)
        {
            return None;
        }
        let [a, b, c] = call.args.as_ref() else {
            return None;
        };
        let values = [
            self.read_intrinsic(a)?,
            self.read_intrinsic(b)?,
            self.read_intrinsic(c)?,
        ];
        let result = hsl(&values, call.pos)?;
        note("bind");
        Some(result)
    }

    fn builtin_owner(&self, call: &FuncCall) -> Option<&'static str> {
        let ns = call.module.as_deref()?;
        if self.used_user_modules.contains_key(ns) {
            return None;
        }
        self.used_modules.get(ns).copied()
    }

    fn number_arg(&self, arg: &CallArg) -> Option<f64> {
        let e = match &arg.value {
            Expr::Paren(inner) => inner.as_ref(),
            e => e,
        };
        match e {
            Expr::Binary {
                op: BinOp::Add,
                lhs,
                rhs,
                ..
            } => Some(self.unitless_leaf(lhs)? + self.unitless_leaf(rhs)?),
            _ => self.unitless_leaf(e),
        }
    }

    pub(super) fn fused_call(&self, call: &FuncCall) -> Option<Value> {
        let flags = FLAGS.get();
        let op = match call.name.as_str() {
            "div" if flags & RATIO != 0 => RATIO,
            "index" if flags & KEYS != 0 => KEYS,
            _ => return None,
        };
        let [a, b] = call.args.as_ref() else {
            return None;
        };
        if !self.allows_intrinsics() || !simple(&call.args) {
            return None;
        }
        match (op, self.builtin_owner(call)?) {
            (RATIO, "math") => {
                let x = self.number_arg(a)?;
                let y = self.number_arg(b)?;
                note("ratio");
                Some(Value::Number(Number::unitless(x / y)))
            }
            (KEYS, "list") => {
                let Expr::Func(inner) = &a.value else {
                    return None;
                };
                let [map] = inner.args.as_ref() else {
                    return None;
                };
                if inner.name != "keys"
                    || !simple(&inner.args)
                    || self.builtin_owner(inner)? != "map"
                {
                    return None;
                }
                let Value::Map(map) = self.read_intrinsic(map)? else {
                    return None;
                };
                let key = self.read_intrinsic(b)?;
                // Preserve the first position and Sass equality, including
                // quoted/unquoted strings and unit conversions.
                let index = map.entries.iter().position(|(k, _)| k.sass_eq(&key));
                note("keys");
                Some(index.map_or(Value::Null, |i| {
                    Value::Number(Number::unitless((i + 1) as f64))
                }))
            }
            _ => None,
        }
    }
}
