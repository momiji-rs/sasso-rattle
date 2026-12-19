"""Add guarded call plans and optional counters to the experiment 28 compiler."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "plans-src"
shutil.copytree(BUILD / "lists-src", dest, dirs_exist_ok=True)
for kind, var in (("function", "func"), ("mixin", "mixin")):
    anchor = f"let saved_env = self.enter_callable({var});"
    replace(dest, "eval/control_flow.rs", anchor,
            f'#[cfg(plan_counts)] crate::probe("{kind}", &{var}.def.name, evaled.0.len());\n        ' + anchor)
anchor = "let saved_env = self.enter_callable(func);"
replace(dest, "eval/control_flow.rs", anchor,
        "#[cfg(plan_counts)] super::plans::observe(&func.def.name, &evaled.0); " + anchor)
shutil.copy(ROOT / "plans/plan.rs", dest / "eval/plans.rs")
for file, anchor, extra in (
    ("eval/mod.rs", "pub(crate) mod output;", "pub(crate) mod plans;"),
    ("eval/mod.rs", "output: output::Slot,", "plan: plans::Slot,"),
    ("eval/scope.rs", "output: Default::default(),", "plan: Default::default(),"),
):
    replace(dest, file, anchor, anchor + "\n    " + extra)
replace(dest, "framework.rs", 'eval::fusion::configure(&mode);',
        'eval::fusion::configure("all"); eval::plans::configure(&mode);')
for anchor, fallback in (
    ("super::templates::render(func, &evaled.0)", "super::plans::render(func, &evaled.0)"),
    ("super::output::include(self,mixin,&evaled,sink)", "super::plans::include(self,mixin,&evaled,sink)"),
):
    replace(dest, "eval/control_flow.rs", anchor, anchor + ".or_else(|| " + fallback + ")")
