// The parser stores the authored spelling. Compare the same ASCII names
// without constructing a lowercase String for every selector pair.
use super::*;

pub(super) fn legacy(name: &str) -> bool {
    let base = name.split(['(', ' ']).next().unwrap_or(name);
    ["before", "after", "first-line", "first-letter"]
        .iter()
        .any(|s| base.eq_ignore_ascii_case(s))
}

pub(super) fn specificity(text: &str) -> u64 {
    let body = text.trim_start_matches(':');
    let (name, arg) = match body.split_once('(') {
        Some((name, rest)) => (name, Some(rest.trim_end_matches(')'))),
        None => (body, None),
    };
    // unvendor only inspects hyphens, so stripping the prefix commutes
    // with ASCII case folding. get() also handles non-ASCII boundaries.
    let base = unvendor(name);
    if base.eq_ignore_ascii_case("where") {
        return 0;
    }
    if let Some(arg) = arg {
        let selectorish = ["is", "matches", "any", "not", "has"]
            .iter()
            .any(|s| base.eq_ignore_ascii_case(s))
            || base
                .get(base.len().saturating_sub(4)..)
                .is_some_and(|tail| tail.eq_ignore_ascii_case("-any"));
        if selectorish {
            if let Some(list) = parse_list(arg) {
                return list.iter().map(complex_specificity).max().unwrap_or(0);
            }
        }
    }
    if text.starts_with("::") {
        1
    } else {
        1000
    }
}
