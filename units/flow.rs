// All dimensional inputs share one exact, simple unit. Register tags are
// checked anew on each invocation, even when the program has been reused.
impl Plan {
    fn valid_units(&self, tagged: &mut [bool; 256]) -> bool {
        for op in &self.code {
            match *op {
                Op::Calc(dst, op, a, b) => {
                    let (x, y) = (tagged[a as usize], tagged[b as usize]);
                    tagged[dst as usize] = match op {
                        BinOp::Add | BinOp::Sub if x == y => x,
                        BinOp::Mul if !(x && y) => x || y,
                        BinOp::Lt | BinOp::Le | BinOp::Gt | BinOp::Ge | BinOp::And => false,
                        _ => return false,
                    };
                }
                // Stores preserve the input tag on every path, including
                // skipped branches and back edges. Scratch locals start bare.
                Op::Move(dst, src) if tagged[dst as usize] != tagged[src as usize] => return false,
                _ => {}
            }
        }
        true
    }
}

#[cfg(reuse_loops)]
struct ResultRow {
    inputs: Box<[u64]>,
    values: Box<[f64]>,
}

#[cfg(reuse_loops)]
impl Plan {
    // The immutable program owns its constants. A validated binding layout
    // makes the same arithmetic independent of the spelling of the common
    // unit. Store magnitudes only and retain the current frame's units.
    fn replay(&self, ev: &Evaluator<'_>, r: &[f64]) -> bool {
        let rows = self.results.borrow();
        if let Some(row) = rows.iter().find(|row| {
            self.bindings
                .iter()
                .zip(&row.inputs)
                .all(|((_, id, _), bits)| r[*id as usize].to_bits() == *bits)
        }) {
            for (name, id, frame) in &self.bindings {
                store(ev, name, *id, *frame, &row.values);
            }
            return true;
        }
        false
    }

    fn snapshot(&self, r: &[f64]) -> Option<Box<[u64]>> {
        (self.results.borrow().len() < 32).then(|| {
            self.bindings
                .iter()
                .map(|(_, id, _)| r[*id as usize].to_bits())
                .collect()
        })
    }
}
