// These counters cannot allocate while the allocation meter is active.
thread_local! {
    static LISTS: [std::cell::Cell<usize>; 7] = const { [const {std::cell::Cell::new(0)}; 7] };
}

fn list_event(name: &str) {
    let slot = match name {
        "checked" => 0,
        "entries" => 1,
        "kept" => 2,
        "parsed" => 3,
        "independent" => 4,
        "extended" => 5,
        "cached" => 6,
        _ => unreachable!(),
    };
    LISTS.with(|all| all[slot].set(all[slot].get() + 1));
}

fn list_report() {
    LISTS.with(|all| eprintln!("LISTS {:?}", all.each_ref().map(std::cell::Cell::get)));
}
