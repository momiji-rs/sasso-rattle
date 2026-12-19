// Extend the paired plan only when its complete loop body is understood.
// An iteration either produces a cached, effect-free row or resumes the
// original evaluator at the same input. No Sass callback is speculative.
use super::*;
use crate::value::{Color, ColorSpace};
use std::rc::Weak;

thread_local! {
    static POLICY: Cell<u8> = const { Cell::new(0) };
}

pub(crate) fn configure(mode: &str) {
    super::configure("all");
    POLICY.set(match mode.trim_end_matches("-c") {
        "off" => 0,
        "eager" => 1,
        "lazy" => 2,
        "rows" => 3,
        _ => panic!("unknown scan mode"),
    });
}

#[inline]
fn count(_event: &str) {
    #[cfg(scan_counts)]
    crate::probe("scan", _event, 0);
}

#[derive(Clone)]
struct Row {
    color: Rc<Color>,
    channel: f64,
    score: Number,
}

pub(crate) struct Projection {
    map: Map,
    inputs: (u64, bool, u64, ColorSpace, usize),
    function: Weak<UserCallable>,
    rows: Vec<Option<Row>>,
}

struct Kernel<'a> {
    names: [&'a str; 6],
    hsl: &'a FuncCall,
    score: &'a FuncCall,
    hue: &'a str,
    saturation: &'a str,
    background: &'a str,
    baseline: &'a str,
    space: ColorSpace,
    index: usize,
    offsets: [f64; 4],
    limit: f64,
    body: &'a [Stmt],
}

fn variable(e: &Expr) -> Option<&str> {
    match e {
        Expr::Var { name, .. } => Some(name),
        _ => None,
    }
}

fn add(e: &Expr) -> Option<(&str, f64)> {
    let Expr::Binary {
        lhs,
        rhs,
        op: BinOp::Add,
        ..
    } = unparen(e)
    else {
        return None;
    };
    let Expr::Number(n, u) = rhs.as_ref() else {
        return None;
    };
    u.is_empty().then_some((variable(lhs)?, *n))
}

fn channel(e: &Expr) -> Option<(&str, ColorSpace, usize)> {
    let Expr::Func(f) = e else { return None };
    let [a, b, c] = f.args.as_ref() else {
        return None;
    };
    if a.name.is_some()
        || b.name.is_some()
        || c.name.as_deref() != Some("space")
        || f.args.iter().any(|a| a.splat)
    {
        return None;
    }
    let Expr::QuotedString(label) = &b.value else {
        return None;
    };
    let Expr::Ident(space) = &c.value else {
        return None;
    };
    let space = ColorSpace::from_name(space.as_plain()?)?;
    let name = label.as_plain()?;
    let idx = space.channel_names().iter().position(|s| *s == name)?;
    Some((variable(&a.value)?, space, idx))
}

impl<'a> Plan<'a> {
    fn lower(&self, ev: &Evaluator<'_>, vars: &'a [String]) -> Option<Kernel<'a>> {
        let [key, item] = vars else { return None };
        let (limit, body) = self.gate?;
        if self.rest.len() != 2 {
            return None;
        }
        let [Stmt::VarDecl(fg), Stmt::VarDecl(r), Stmt::VarDecl(flag), Stmt::VarDecl(lum)] =
            self.setup
        else {
            return None;
        };
        if ![fg, r, flag, lum].into_iter().all(|v| ordinary(v))
            || r.name != self.result
            || flag.name != self.flag
            || !matches!(&r.value,Expr::Number(_,u) if u.is_empty())
            || !matches!(flag.value, Expr::Bool(false))
        {
            return None;
        }
        let names = [
            key.as_str(),
            item.as_str(),
            &fg.name,
            &r.name,
            &flag.name,
            &lum.name,
        ];
        for (i, name) in names.iter().enumerate() {
            if names[..i].contains(name)
                || (i >= 2 && ev.scopes.iter().any(|s| s.borrow().contains_key(name)))
            {
                return None;
            }
        }
        let (Expr::Func(hsl), Expr::Func(score)) = (&fg.value, &lum.value) else {
            return None;
        };
        let [h, s, l] = hsl.args.as_ref() else {
            return None;
        };
        let [arg] = score.args.as_ref() else {
            return None;
        };
        if hsl.name != "hsl"
            || hsl.module.is_some()
            || score.module.is_none()
            || [h, s, l, arg].iter().any(|a| a.name.is_some() || a.splat)
            || variable(&l.value)? != item
            || variable(&arg.value)? != fg.name
        {
            return None;
        }
        let hue = variable(&h.value)?;
        let saturation = variable(&s.value)?;
        let (foreground, space, index) = channel(self.left)?;
        let (background, other, j) = channel(self.right)?;
        if foreground != fg.name || space != other || index != j {
            return None;
        }
        // The two divisions must exchange the same operands. Preserve
        // all four literals and the source order of each addition.
        let (a, w) = add(&self.yes.args[0].value)?;
        let (baseline, x) = add(&self.yes.args[1].value)?;
        let (b, y) = add(&self.no.args[0].value)?;
        let (d, z) = add(&self.no.args[1].value)?;
        if a != lum.name
            || b != baseline
            || d != a
            || [hue, saturation, background, baseline]
                .iter()
                .any(|n| names.contains(n))
        {
            return None;
        }
        Some(Kernel {
            names,
            hsl,
            score,
            hue,
            saturation,
            background,
            baseline,
            space,
            index,
            offsets: [w, x, y, z],
            limit,
            body,
        })
    }
}

struct Inputs {
    function: Rc<UserCallable>,
    hue: Number,
    saturation: Number,
    background: f64,
    baseline: f64,
}

impl Kernel<'_> {
    fn read_channel(&self, ev: &Evaluator<'_>, c: &Rc<Color>) -> f64 {
        use crate::builtins::{channel_number, convert_modern, legacy_to_modern};
        ev.shade_channel(c, self.space, self.index, || {
            let mc = convert_modern(&legacy_to_modern(c), self.space);
            channel_number(
                self.space,
                self.index,
                mc.channels[self.index].unwrap_or(0.0),
            )
        })
        .value
    }

    // Only a run of skipped rows may share the captured outer bindings.
    // Reload every input and callee after executing any threshold body.
    fn snapshot(
        &self,
        ev: &mut Evaluator<'_>,
        p: &Plan<'_>,
        map: &Map,
        rows: bool,
    ) -> Option<Inputs> {
        if !ev.absent_function("hsl")
            || !ev.star_modules.is_empty()
            || !ev.star_user_modules.is_empty()
            || Rc::strong_count(ev.scopes.last()?) != 1
        {
            return None;
        }
        let (Expr::Func(left), Expr::Func(right)) = (p.left, p.right) else {
            return None;
        };
        for (f, module) in [
            (left.as_ref(), "color"),
            (right.as_ref(), "color"),
            (p.yes, "math"),
            (p.no, "math"),
        ] {
            if !matches!(ev.resolve_site(f,f.module.as_deref()?),Some(early::Resolved::Builtin(m)) if m==module)
            {
                return None;
            }
        }
        let early::Resolved::User(function) =
            ev.resolve_site(self.score, self.score.module.as_deref()?)?
        else {
            return None;
        };
        function.memo.get()?.as_deref()?.current(&function)?;
        let Value::Number(hue) = ev.lookup(self.hue)? else {
            return None;
        };
        let Value::Number(saturation) = ev.lookup(self.saturation)? else {
            return None;
        };
        let Value::Number(base) = ev.lookup(self.baseline)? else {
            return None;
        };
        let Value::Color(bg) = ev.lookup(self.background)? else {
            return None;
        };
        if !base.is_unitless()
            || hue.has_complex_units()
            || saturation.has_complex_units()
            || !matches!(hue.unit(), "" | "deg")
            || saturation.unit() != "%"
            || !hue.value.is_finite()
            || !saturation.value.is_finite()
        {
            return None;
        }
        if rows {
            let inputs = (
                hue.value.to_bits(),
                hue.unit() == "deg",
                saturation.value.to_bits(),
                self.space,
                self.index,
            );
            let same = ev.projection.as_ref().is_some_and(|old| {
                old.inputs == inputs
                    && Rc::ptr_eq(&old.map.entries, &map.entries)
                    && old.function.as_ptr() == Rc::as_ptr(&function)
            });
            if !same {
                count("reset");
                ev.projection = Some(Box::new(Projection {
                    map: map.clone(),
                    inputs,
                    function: Rc::downgrade(&function),
                    rows: vec![None; map.entries.len()],
                }));
            }
        }
        count("snapshot");
        Some(Inputs {
            function,
            hue,
            saturation,
            background: self.read_channel(ev, &bg),
            baseline: base.value,
        })
    }

    fn row(
        &self,
        ev: &mut Evaluator<'_>,
        input: &Inputs,
        i: usize,
        l: &Value,
        rows: bool,
    ) -> Option<Row> {
        if rows {
            if let Some(row) = &ev.projection.as_ref()?.rows[i] {
                count("reuse");
                return Some(row.clone());
            }
        }
        let args = [
            Value::Number(input.hue.clone()),
            Value::Number(input.saturation.clone()),
            l.clone(),
        ];
        let Value::Color(color) = intrinsic::hsl(ev, &args, self.hsl.pos)? else {
            return None;
        };
        let f = &input.function;
        let Value::Number(score) = ev.cached_color(f, f.memo.get()?.as_deref()?, color.clone())?
        else {
            return None;
        };
        if !score.is_unitless() {
            return None;
        }
        let row = Row {
            channel: self.read_channel(ev, &color),
            color,
            score,
        };
        if rows {
            ev.projection.as_mut()?.rows[i] = Some(row.clone());
        }
        count("compute");
        Some(row)
    }
}

impl<'a> Plan<'a> {
    pub(in crate::eval) fn scan(
        &self,
        ev: &mut Evaluator<'_>,
        vars: &'a [String],
        items: &Value,
        parents: &[String],
        sink: &mut Sink<'_>,
        start: &mut usize,
    ) -> Result<(), Error> {
        let mode = POLICY.get();
        if mode == 0 {
            return Ok(());
        }
        let Value::Map(map) = items else {
            return Ok(());
        };
        let Some(k) = self.lower(ev, vars) else {
            return Ok(());
        };
        crate::stack::check()?;
        count("plan");
        let rows = mode == 3 && map.entries.len() <= 64;
        let [w, x, y, z] = k.offsets;
        let mut inputs = None;
        for (i, (key, l)) in map.entries.iter().enumerate() {
            if inputs.is_none() {
                inputs = k.snapshot(ev, self, map, rows);
            }
            let Some(input) = &inputs else {
                count("guard");
                break;
            };
            let Some(row) = k.row(ev, input, i, l, rows) else {
                count("miss");
                break;
            };
            let flag = row.channel > input.background;
            let ratio = if flag {
                (row.score.value + w) / (input.baseline + x)
            } else {
                (input.baseline + y) / (row.score.value + z)
            };
            let enter = ratio > k.limit;
            if enter || mode == 1 {
                count("bind");
                let values = [
                    key.clone(),
                    l.clone(),
                    Value::Color(row.color),
                    Value::Number(Number::unitless(ratio)),
                    Value::Bool(flag),
                    Value::Number(row.score),
                ];
                for (name, v) in k.names.iter().zip(values) {
                    ev.set_local(name, v, VarSpan::default());
                }
            }
            if enter {
                count("enter");
                // User code can change outer bindings and run nested scans.
                inputs = None;
                ev.push_scope(true);
                let result = ev.exec(k.body, parents, sink);
                ev.pop_scope();
                result?;
            } else {
                count("skip");
            }
            *start = i + 1;
        }
        Ok(())
    }
}
