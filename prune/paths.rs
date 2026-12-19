use super::*;

// A functional pseudo may extend its argument, even if its own text does
// not match a target. Leave that work, including the depth guard, intact.
pub(super) fn inert(compound: &Compound, extensions: &[Extension]) -> bool {
    compound.simples.iter().all(|s| {
        !matches!(s, Simple::Pseudo(p) if p.contains('('))
            && !extensions.iter().any(|e| e.target.as_ref() == Some(s))
    })
}

pub(super) type Products = Vec<(Complex, bool, bool)>;

// A bare simple has only one axis. With no self-kept simples to unify,
// each usable extender already is the complete product.
pub(super) fn bare(
    input: &Complex,
    in_break: bool,
    in_orig: bool,
    scope: Option<&str>,
    extensions: &[Extension],
    breaks: &FxHashSet<Complex>,
) -> Option<Products> {
    let [part] = &input.components[..] else {
        return None;
    };
    let [target] = &part.compound.simples[..] else {
        return None;
    };
    if !part.combinators.is_empty()
        || !input.trailing.is_empty()
        || matches!(target, Simple::Pseudo(p) if p.contains('('))
    {
        return None;
    }

    let mut out = Vec::new();
    let mut seen = FxHashSet::default();
    // Build the same store-local original set once, even with many extenders.
    let originals: FxHashSet<&Complex> = match scope {
        Some(s) => extensions
            .iter()
            .filter(|e| !e.derived && e.origin == s)
            .flat_map(|e| e.extenders.iter())
            .collect(),
        None => FxHashSet::default(),
    };
    for ext in extensions {
        if ext.target.as_ref() != Some(target) {
            continue;
        }
        ext.matched.set(true);
        for c in &ext.extenders {
            // Both levels deduplicate by rendered text, in encounter order.
            if out.is_empty() {
                seen.insert(input.render());
                out.push((
                    input.clone(),
                    in_break,
                    in_orig || originals.contains(input),
                ));
            }
            #[cfg(prune_counts)]
            crate::probe("bare", "candidate", 0);
            if c.trailing.len() > 1 || c.components.iter().any(|p| p.combinators.len() > 1) {
                #[cfg(prune_counts)]
                crate::probe("bare", "useless", 0);
                continue;
            }
            if seen.insert(c.render()) {
                out.push((
                    c.clone(),
                    in_break || breaks.contains(c),
                    originals.contains(c),
                ));
                #[cfg(prune_counts)]
                crate::probe("bare", "kept", 0);
            } else {
                #[cfg(prune_counts)]
                crate::probe("bare", "duplicate", 0);
            }
        }
    }
    if out.is_empty() {
        out.push((input.clone(), in_break, in_orig));
    }
    #[cfg(prune_counts)]
    crate::probe("complex", "bare", 0);
    Some(out)
}

// Visit the exact prefix of axes the original product builder would use.
// Its 100,000 threshold is tested after a complete axis, even when the next
// axis would have no choices. The first component varies fastest.
pub(super) fn visit(axes: &[Vec<(DComplex, bool)>], mut emit: impl FnMut(&DComplex, bool)) {
    let mut size = 1usize;
    let mut width = 0;
    for opts in axes {
        if opts.is_empty() {
            return;
        }
        width += 1;
        size = size.saturating_mul(opts.len());
        if size > 100_000 {
            break;
        }
    }
    let axes = &axes[..width];
    #[cfg(prune_counts)]
    crate::probe("paths", "product", size);
    if let [axis] = axes {
        for (c, flag) in axis {
            emit(c, *flag);
        }
        return;
    }
    let mut path = Vec::with_capacity(width);
    for mut index in 0..size {
        path.clear();
        let mut flag = false;
        for opts in axes {
            let (c, f) = &opts[index % opts.len()];
            index /= opts.len();
            flag |= *f;
            path.push(c);
        }
        for c in weave_path(&path) {
            emit(&c, flag);
        }
    }
}
