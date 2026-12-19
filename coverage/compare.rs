// Project both representations onto a compound and its outgoing combinators.
// Complex stores the edge on the next component. Weaving already uses TComp,
// which stores it on the current component. Inspect edges on the full slice
// so the last parent retains its edge to the subject.
use super::*;

trait Link: Sized {
    fn compound(&self) -> &Compound;
    fn outgoing(parts: &[Self], i: usize) -> &[Combinator];
}

impl Link for ComplexComponent {
    fn compound(&self) -> &Compound {
        &self.compound
    }

    fn outgoing(parts: &[Self], i: usize) -> &[Combinator] {
        // The caller has ruled out trailing operators.
        parts.get(i + 1).map_or(&[], |next| &next.combinators)
    }
}

impl Link for TComp {
    fn compound(&self) -> &Compound {
        &self.compound
    }

    fn outgoing(parts: &[Self], i: usize) -> &[Combinator] {
        &parts[i].combinators
    }
}

pub(super) fn covers(a: &Complex, b: &Complex) -> bool {
    let valid = |c: &Complex| {
        c.trailing.is_empty() && c.components.first().is_some_and(|part| part.combinators.is_empty())
    };
    valid(a) && valid(b) && matches_chain(&a.components[..], &b.components[..])
}

pub(super) fn trailing(a: &[TComp], b: &[TComp]) -> bool {
    let valid = |parts: &[TComp]| parts.last().is_some_and(|part| part.combinators.is_empty());
    valid(a) && valid(b) && matches_chain(a, b)
}

// Both lists are nonempty and have no trailing operators. As in the pinned
// matcher, commit to the first compatible compound without backtracking.
fn matches_chain<C: Link>(a: &[C], b: &[C]) -> bool {
    let last = b.len() - 1;
    let mut start = 0;
    let mut previous = None;
    for (i, part) in a.iter().enumerate() {
        if a.len() - i > b.len() - start {
            return false;
        }
        let edges = C::outgoing(a, i);
        if edges.len() > 1 {
            return false;
        }
        if i + 1 == a.len() {
            if (start..last).any(|j| C::outgoing(b, j).len() > 1) {
                return false;
            }
            // Only selector pseudos like :is(.ancestor > .subject) need an
            // owned parent list when they construct a recursive target.
            return compound_with_parents(part.compound(), b[last].compound(), || {
                (start..last)
                    .map(|j| TComp {
                        compound: b[j].compound().clone(),
                        combinators: C::outgoing(b, j).to_vec(),
                    })
                    .collect()
            });
        }

        let mut end = start;
        while end < last {
            let run = C::outgoing(b, end);
            if run.len() > 1 {
                return false;
            }
            if compound_is_superselector(part.compound(), b[end].compound(), &[]) {
                break;
            }
            end += 1;
        }
        if end == last {
            return false;
        }
        if start < end {
            match previous {
                None => {}
                Some(Combinator::FollowingSibling) => {
                    if !(start..end).all(|j| is_supercombinator(previous, C::outgoing(b, j).first().copied())) {
                        return false;
                    }
                }
                Some(_) => return false,
            }
        }

        let join = edges.first().copied();
        if !is_supercombinator(join, C::outgoing(b, end).first().copied()) {
            return false;
        }
        start = end + 1;
        previous = join;
        if i + 2 == a.len() {
            match join {
                Some(Combinator::FollowingSibling) => {
                    if !(start..last).all(|j| is_supercombinator(join, C::outgoing(b, j).first().copied())) {
                        return false;
                    }
                }
                Some(_) if start < last => return false,
                _ => {}
            }
        }
    }
    false
}
