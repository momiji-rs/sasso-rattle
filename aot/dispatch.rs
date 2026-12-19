// Appended to the lowering and interpreter from experiment 06.
use std::cell::{Cell, OnceCell};

#[derive(Clone, Copy, PartialEq)]
enum Mode {
    Tree,
    Vm,
    Reuse,
    Native,
    Trace,
}

thread_local! {
    static MODE: Cell<Mode> = const { Cell::new(Mode::Vm) };
    static AUDIT: Cell<bool> = const { Cell::new(false) };
    static COUNTS: Cell<[usize; 8]> = const { Cell::new([0; 8]) };
}

pub(crate) fn configure(mode: &str) {
    let mode = mode.trim_end_matches("-c");
    AUDIT.set(mode.starts_with("audit-"));
    MODE.set(match mode.trim_start_matches("audit-") {
        "tree" => Mode::Tree,
        "vm" => Mode::Vm,
        "reuse" => Mode::Reuse,
        "native" => Mode::Native,
        "trace" => Mode::Trace,
        _ => panic!("unknown evaluation mode"),
    });
}

pub(crate) fn report() {
    if AUDIT.get() {
        eprintln!("AOT_COUNTS {:?}", COUNTS.get());
    }
}

// Compare the entire instruction stream, including register allocation and
// branch targets. All literals and variable values remain runtime inputs.
fn signature(code: &[Op], count: usize) -> Vec<u32> {
    let mut words = Vec::with_capacity(code.len() + 1);
    words.push(count as u32);
    for op in code {
        let word = match *op {
            Op::Calc(d, op, a, b) => {
                let kind = match op {
                    BinOp::Add => 1,
                    BinOp::Sub => 2,
                    BinOp::Mul => 3,
                    BinOp::Lt => 4,
                    BinOp::Gt => 5,
                    BinOp::Le => 6,
                    BinOp::Ge => 7,
                    BinOp::And => 8,
                    _ => unreachable!(),
                };
                u32::from_le_bytes([kind, d, a, b])
            }
            Op::Move(d, s) => u32::from_le_bytes([9, d, s, 0]),
            Op::Unless(t, dest) => 10 | (u32::from(t) << 8) | ((dest as u32) << 16),
            Op::Jump(dest) => 11 | ((dest as u32) << 16),
        };
        words.push(word);
    }
    words
}

type Kernel = fn(&mut [f64]) -> Option<usize>;
pub(crate) type Slot = OnceCell<Box<Plan>>;

pub(crate) struct Plan {
    code: Vec<Op>,
    seed: Vec<f64>,
    bindings: Vec<(String, Reg, Option<usize>)>,
    native: Option<Kernel>,
}

impl Plan {
    fn new(m: Machine<'_>, mode: Mode) -> Self {
        let native = match mode {
            Mode::Trace => {
                eprintln!("AOT_TRACE {:?}", signature(&m.code, m.values.len()));
                None
            }
            #[cfg(not(trace_only))]
            Mode::Native => kernels::lookup(&signature(&m.code, m.values.len())),
            _ => None,
        };
        let mut seed = m.values;
        let bindings = m
            .vars
            .into_iter()
            .map(|(name, id, scope)| {
                seed[id as usize] = 0.0;
                (name.to_owned(), id, scope)
            })
            .collect();
        Self {
            code: m.code,
            seed,
            bindings,
            native,
        }
    }

    fn bind(&self, ev: &Evaluator<'_>) -> Option<Vec<f64>> {
        let mut r = self.seed.clone();
        for (name, id, expected) in &self.bindings {
            let mut found = None;
            for (i, frame) in ev.scopes.iter().enumerate().rev() {
                if let Some(value) = frame.borrow().get(name.as_str()) {
                    let Value::Number(n) = value else { return None };
                    if i == 0 || !n.is_unitless() {
                        return None;
                    }
                    r[*id as usize] = n.value;
                    found = Some(i);
                    break;
                }
            }
            // Also reject scratch variables that now shadow an existing name.
            if found != *expected {
                return None;
            }
        }
        Some(r)
    }
}

fn store(ev: &Evaluator<'_>, name: &str, slot: Reg, frame: Option<usize>, r: &[f64]) {
    if let Some(i) = frame {
        *ev.scopes[i].borrow_mut().get_mut(name).unwrap() =
            Value::Number(Number::unitless(r[slot as usize]));
    }
}

pub(super) fn attempt(ev: &Evaluator<'_>, cond: &Expr, body: &[Stmt], slot: &Slot) -> Option<()> {
    let mode = MODE.get();
    if mode == Mode::Tree || ev.options.source_map {
        return None;
    }
    let mut counts = COUNTS.get();
    let mut execute = || {
        counts[0] += 1;
        if slot.get().is_none() {
            let mut m = Machine::default();
            m.block(ev, cond, body, true, 0)?;
            counts[1] += 1;
            if mode == Mode::Vm {
                let steps = Machine::run(&m.code, &mut m.values);
                counts[4] += 1;
                counts[6] += usize::from(steps.is_none());
                counts[7] += steps?;
                for (name, id, frame) in m.vars {
                    store(ev, name, id, frame, &m.values);
                }
                return Some(());
            }
            slot.set(Box::new(Plan::new(m, mode))).ok()?;
        } else {
            counts[2] += 1;
        }
        let plan = slot.get()?;
        let Some(mut r) = plan.bind(ev) else {
            counts[3] += 1;
            return None;
        };
        let steps = if let Some(kernel) = plan.native {
            counts[5] += 1;
            kernel(&mut r)
        } else {
            counts[4] += 1;
            Machine::run(&plan.code, &mut r)
        };
        counts[6] += usize::from(steps.is_none());
        counts[7] += steps?;
        for (name, id, frame) in &plan.bindings {
            store(ev, name, *id, *frame, &r);
        }
        Some(())
    };
    let result = execute();
    if AUDIT.get() {
        COUNTS.set(counts);
    }
    result
}

#[cfg(test)]
#[test]
fn native_fuel_boundary() {
    // The count-down region executes seven instructions per iteration
    // plus two on exit. Check both sides of the VM's fuel limit.
    configure("audit-native");
    for n in [0, 1, 14285, 14286] {
        COUNTS.set([0; 8]);
        let source = format!(
            "@function step($n, $acc) {{
              @while $n > 0 {{ $acc: $acc + 1; $n: $n - 1; }}
              @return $acc;
            }}
            .step {{ result: step({n}, 9); }}"
        );
        configure("tree");
        let expected = crate::compile(&source, &Default::default()).unwrap();
        configure("audit-native");
        let css = crate::compile(&source, &Default::default()).unwrap();
        let counts = COUNTS.get();
        report();
        assert_eq!(css, expected);
        assert_eq!(counts[5], 1);
        assert_eq!(counts[6], usize::from(n * 7 + 2 >= 100_000));
    }
    configure("vm");
}
