"""Observe accepted calls separately from interpreter frames and completed loop programs."""
import shutil
import sys

from builtin_source import BUILD, ROOT, replace

mode = sys.argv[1]
source = "chains" if mode == "joined" else "units"
dest = BUILD / f"units-{mode}-probe-src"
shutil.copytree(BUILD / f"{source}-src", dest, dirs_exist_ok=True)
file = "eval/specialize.rs"
anchor = "    let v = execute(ev, f, p, &values[..args.len()])?;"
replace(dest, file, anchor, anchor + '\n    trace(f, "leaf", &values[..args.len()]);')
anchor = "    let v = execute(ev, f, p, &args.0);"
replace(dest, file, anchor, anchor + '\n    if v.is_some() { trace(f, "call", &args.0); }')
with (dest / file).open("a") as out:
    out.write("\n" + (ROOT / "units/trace.rs").read_text())
file = "eval/control_flow.rs"
anchor = "        let path = super::pathmemo::lookup(self, func, &evaled);"
replace(dest, file, anchor, '        super::specialize::trace(func, "slow", &evaled.0);\n' + anchor)
file = "eval/registers.rs"
anchor = "        counts[7] += steps?;\n        for (name, id, frame) in &plan.bindings {"
replace(dest, file, anchor, """        crate::probe("loop", if plan.native.is_some() { "native" } else { "vm" }, steps.unwrap_or(0));
""" + anchor)
anchor = "    let result = execute();"
replace(dest, file, anchor, anchor + '\n    crate::probe("attempt", if result.is_some() { "ok" } else { "miss" }, 0);')
file = "eval/expr.rs"
anchor = "pub(super) fn eval_expr(&mut self, expr: &Expr) -> Result<Value, Error> {"
replace(dest, file, anchor, anchor + '\n        crate::probe("calls", "owned", 0);')
(dest / "framework.rs").touch()
