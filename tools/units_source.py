"""Extend the existing Rattle loop and function programs with guarded reuse."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "units-src"
shutil.copytree(BUILD / "chains-src", dest, dirs_exist_ok=True)
file = "eval/registers.rs"
replace(dest, file, """                if i == 0 || !n.is_unitless() {
                    return None;
                }
                let id""", """                if i == 0 || (MODE.get() == Mode::Vm && !n.is_unitless()) {
                    return None;
                }
                let id""")
anchor = "    native: Option<Kernel>,"
replace(dest, file, anchor, anchor + """
    #[cfg(reuse_loops)]
    results: RefCell<Vec<ResultRow>>,""")
anchor = "            bindings,\n            native,"
replace(dest, file, anchor, anchor + """
            #[cfg(reuse_loops)]
            results: RefCell::default(),""")
anchor = "        let mut r = self.seed.clone();"
replace(dest, file, anchor, anchor + """
        let mut tagged = [false; 256];
        let mut common: Option<Number> = None;""")
replace(dest, file, """                    if i == 0 || !n.is_unitless() {
                        return None;
                    }""", """                    if i == 0 || n.has_complex_units() {
                        return None;
                    }
                    if !n.is_unitless() {
                        if let Some(first) = &common {
                            if first.unit() != n.unit() { return None; }
                        } else {
                            common = Some(n.clone());
                        }
                        tagged[*id as usize] = true;
                    }""")
anchor = "        Some(r)\n    }\n}\n\nfn store"
replace(dest, file, anchor, """        if common.is_some() {
            if !self.valid_units(&mut tagged) { return None; }
            #[cfg(units_counts)]
            crate::probe("tags", "accepted", 0);
        }
""" + anchor)
replace(dest, file, """        *ev.scopes[i].borrow_mut().get_mut(name).unwrap() =
            Value::Number(Number::unitless(r[slot as usize]));""", """        let mut frame = ev.scopes[i].borrow_mut();
        let Some(Value::Number(n)) = frame.get_mut(name) else { unreachable!() };
        n.value = r[slot as usize];""")
anchor = "        let steps = if let Some(kernel) = plan.native {"
replace(dest, file, anchor, """        #[cfg(reuse_loops)]
        if plan.replay(ev, &r) {
            #[cfg(units_counts)]
            crate::probe("tags", "replayed", 0);
            return Some(());
        }
        #[cfg(reuse_loops)]
        let snapshot = plan.snapshot(&r);
""" + anchor)
anchor = "        counts[7] += steps?;\n        for (name, id, frame) in &plan.bindings {"
replace(dest, file, anchor, """        #[cfg(reuse_loops)]
        if steps.is_some() {
            if let Some(inputs) = snapshot {
                plan.results.borrow_mut().push(ResultRow { inputs, values: r.clone().into_boxed_slice() });
            }
        }
""" + anchor)
with (dest / file).open("a") as out:
    out.write("\n" + (ROOT / "units/flow.rs").read_text())

file = "eval/specialize.rs"
anchor = "    kernel: Native,"
replace(dest, file, anchor, anchor + """
    #[cfg(kernel_cache)]
    results: RefCell<HashMap<[u64; 3], f64>>,""")
anchor = "        globals: b.globals,\n        kernel,"
replace(dest, file, anchor, anchor + """
        #[cfg(kernel_cache)]
        results: RefCell::default(),""")
anchor = "    let n = (p.kernel)(&mut r[..p.seed.len()], crate::value::fuzzy_eq)?;"
replace(dest, file, anchor, """    #[cfg(kernel_cache)]
    let n = p.invoke(&mut r[..p.seed.len()], &f.def.name)?;
    #[cfg(not(kernel_cache))]
""" + anchor)
with (dest / file).open("a") as out:
    out.write("\n" + (ROOT / "units/cache.rs").read_text())
(dest / "framework.rs").touch()
