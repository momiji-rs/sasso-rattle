"""Count user dispatches, full frames and clones by active rendering step."""
import shutil
import sys

from audit_source import GROUPS
from builtin_source import BUILD, ROOT, replace
from reads_phases import instrument as phase_source


def instrument(source):
    label = f"passargs-{source}"
    phase_source(source, label)
    dest = BUILD / f"{label}-phase-src"
    shutil.copyfile(ROOT / "passargs/observer.rs", dest / "trace.rs")
    with (dest / "framework.rs").open("a") as out:
        out.write("\nmod trace;\n")
        for group in ("functions", "mixins"):
            out.write(f"const {group.upper()}: usize = {GROUPS.index(group)+1};\n")
    replace(dest, "value.rs", 'crate::probe("phase", crate::reads_probe::kind(self), crate::OWNER.get());',
            "crate::trace::cloned(self);")
    for file, method, code in (
        ("control_flow", "call_function", 'Call::enter("fn", &func.def.name)'),
        ("control_flow", "exec_include", 'Call::enter("include", name)'),
        ("control_flow", "run_mixin", 'Call::enter("mixin", &mixin.def.name)'),
        ("templates", "append", 'Region::enter("template")'),
        ("plans", "gather", 'Region::enter("gather")'),
        ("output", "positional" if source == "passargs" else "include", 'Region::enter("output")'),
    ):
        path = f"eval/{file}.rs"
        s = (dest / path).read_text()
        i = s.index("fn " + method + ("<" if source == "passargs" and method == "gather" else "("))
        anchor = s[i:s.index("{", i)+1]
        replace(dest, path, anchor, anchor + f"\n    let _trace = crate::trace::{code};")
    for var in ("func", "mixin"):
        anchor = f"let saved_env = self.enter_callable({var});"
        replace(dest, "eval/control_flow.rs", anchor, "crate::trace::frame(); " + anchor)


if __name__ == "__main__":
    instrument(sys.argv[1])
