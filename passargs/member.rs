// Read from the defining module on every use. Forwarded names continue
// through Module::var. Never retain a RefCell borrow across evaluation.
#[cfg(pass_member)]
fn append_member(module: &Module, name: &str, out: &mut String) -> Option<()> {
    if module.var_origin(name).is_some() {
        return interp_checked_into(out, &module.var(name)?.without_slash()).ok();
    }
    let vars = module.vars.borrow();
    let value = module.local_var(&vars, name)?;
    if let Value::Str(s) = value {
        out.push_str(&s.text);
        return Some(());
    }
    interp_checked_into(out, &value.read_binding()).ok()
}
