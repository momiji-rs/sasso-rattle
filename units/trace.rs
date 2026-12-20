pub(super) fn trace(f: &UserCallable, route: &str, args: &[Value]) {
    if f.def.name != "divide" {
        return;
    }
    let origin = f.origin.diag_url.rsplit('/').next().unwrap_or_default();
    let mut key = String::new();
    for arg in args {
        use std::fmt::Write;
        match arg {
            Value::Number(n) => {
                let unit = if n.has_complex_units() {
                    "compound"
                } else {
                    n.unit()
                };
                write!(key, ":{:016x}@{}", n.value.to_bits(), unit).unwrap();
            }
            _ => write!(key, ":{}", arg.type_name()).unwrap(),
        }
    }
    crate::probe("divide", &format!("{origin}:{route}{key}"), 0);
}
