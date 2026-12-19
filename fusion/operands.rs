// Extend the existing per-call recipes rather than attaching a second
// expression cache to every binary AST node.
impl Evaluator<'_> {
    pub(super) fn channel_operand(&self, f: &FuncCall) -> Option<(ColorSpace, usize, f64)> {
        use crate::builtins::{channel_number, convert_modern, legacy_to_modern};
        let plan = f
            .recipe
            .get_or_init(|| prepare("color", &f.name, &f.args))
            .as_ref()?;
        let Op::Channel(space, index, Some(cache)) = &plan.op else {
            return None;
        };
        let Expr::Var { name, hint, .. } = &f.args[0].value else {
            return None;
        };
        self.read_site(name, hint, |v| {
            let Value::Color(c) = v else { return None };
            let number = cache.read(c, || {
                let mc = convert_modern(&legacy_to_modern(c), *space);
                channel_number(*space, *index, mc.channels[*index].unwrap_or(0.0))
            });
            Some((*space, *index, number.value))
        })?
    }

    pub(super) fn pair_lookup(&self, f: &FuncCall, map: &Map) -> Option<Option<Value>> {
        let plan = f
            .recipe
            .get_or_init(|| prepare("global", &f.name, &f.args))
            .as_ref()?;
        let Op::Map(true, Some(key), last) = &plan.op else {
            return None;
        };
        let current = Rc::downgrade(&map.entries);
        let mut slot = last.borrow_mut();
        let pos = match slot.as_ref() {
            Some(reuse::Lookup::Pair(old, i)) if old.ptr_eq(&current) => *i,
            _ => {
                let i = self.key_position(map, key);
                *slot = Some(reuse::Lookup::Pair(current, i));
                i
            }
        };
        Some(pos.map(|i| map.entries[i].1.clone().without_slash()))
    }
}
