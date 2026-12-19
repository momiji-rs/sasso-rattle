use super::*;

// One ASCII class at the root has no parent, escape, selector list,
// placeholder, combinator, line break or keyframe syntax to resolve.
pub(super) fn class(text: &str) -> bool {
    let [b'.', first, tail @ ..] = text.as_bytes() else {
        return false;
    };
    (first.is_ascii_alphabetic() || *first == b'_')
        && tail
            .iter()
            .all(|c| c.is_ascii_alphanumeric() || matches!(c, b'_' | b'-'))
}

// Nested Sass addition preserves the left operand's quotedness. Interpolation
// discards it. Only read variables, and write nothing until all three reads
// have succeeded and proved the absence of arithmetic or serialization.
pub(super) fn join(ev: &Evaluator<'_>, expr: &Expr, out: &mut String) -> bool {
    let Expr::Binary {
        op: BinOp::Add,
        lhs,
        rhs: c,
        ..
    } = expr
    else {
        return false;
    };
    let Expr::Binary {
        op: BinOp::Add,
        lhs: a,
        rhs: b,
        ..
    } = &**lhs
    else {
        return false;
    };
    let read = |x: &Expr| {
        let Expr::Var { name, hint, .. } = x else {
            return None;
        };
        ev.read_site(name, hint, |v| match v {
            Value::Str(s) => Some(Rc::clone(&s.text)),
            _ => None,
        })?
    };
    let (Some(a), Some(b), Some(c)) = (read(a), read(b), read(c)) else {
        return false;
    };
    out.reserve(a.len() + b.len() + c.len());
    out.push_str(&a);
    out.push_str(&b);
    out.push_str(&c);
    #[cfg(leaf_counts)]
    crate::probe("rule", "joined", 0);
    true
}

impl Sink<'_> {
    // A single completed rule is always visible to the grouping logic.
    // Keep an ordinary OutNode for later module-scoped extension and emit.
    pub(super) fn emit_leaf(&mut self, node: OutNode, allow_group_end: bool) {
        let end = if allow_group_end {
            OutNode::GroupEnd
        } else {
            OutNode::AtRootPackTight
        };
        match self {
            Sink::Top(out) => {
                #[cfg(leaf_counts)]
                crate::probe("leaf", "top", 0);
                push_single_group(out, node);
                out.push(end);
            }
            Sink::Rule { .. } => {
                #[cfg(leaf_counts)]
                crate::probe("leaf", "nested", 0);
                self.flush_rule_block();
                if let Sink::Rule { nested, .. } = self {
                    nested.push(node);
                }
            }
            Sink::AtRoot { body, group_ends } => {
                #[cfg(leaf_counts)]
                crate::probe("leaf", "root", 0);
                body.push(node);
                if *group_ends {
                    body.push(end);
                }
            }
        }
    }
}
