// One single-threaded observer process per input. No formatting, dynamic
// allocation or destructors in the hooks called by the global allocator.
thread_local! {
    static AREA: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
    static DATA: std::cell::Cell<[[usize; 5]; 7]> = const { std::cell::Cell::new([[0; 5]; 7]) };
}

struct Area(usize);

impl Area {
    fn enter(id: usize) -> Self {
        let old = Self(AREA.replace(id));
        record(0, 1);
        old
    }
}

impl Drop for Area {
    fn drop(&mut self) {
        AREA.set(self.0);
    }
}

fn record(field: usize, n: usize) {
    let id = AREA.get();
    if id != 0 {
        let mut data = DATA.get();
        data[id][field] += n;
        DATA.set(data);
    }
}

fn measure_storage() {
    use std::mem::size_of;
    let data = DATA.get();
    let sizes = [
        size_of::<ast::Stmt>(),
        size_of::<ast::Expr>(),
        size_of::<ast::Template>(),
        size_of::<ast::CallArg>(),
        size_of::<value::Value>(),
        size_of::<value::List>(),
        size_of::<value::Number>(),
        size_of::<(String, value::Value)>(),
    ];
    eprintln!("STORAGE [{sizes:?},{data:?}]");
}
