"""Split builtin clone traffic among global calls, module wrappers and module bodies."""
import shutil
import sys
from audit_source import GROUPS
from builtin_source import BUILD, ROOT, replace
from reads_phases import instrument as phase_source


def instrument(source):
    label = f"callcost-{source}"
    phase_source(source, label)
    dest = BUILD / f"{label}-phase-src"
    shutil.copyfile(ROOT / "callcost/observer.rs", dest / "operation.rs")
    with (dest / "framework.rs").open("a") as out:
        out.write(f"\nmod operation;\nconst BUILTIN_GROUP: usize = {GROUPS.index('builtins')+1};\n")
    replace(dest, "value.rs", 'crate::probe("phase", crate::reads_probe::kind(self), crate::OWNER.get());',
            "crate::operation::cloned(self);")
    for file, method, args in (("builtins/mod.rs", "call_dispatched", '"global", name'),
                               ("builtins/mod.rs", "call_module", "module, member"),
                               ("eval/meta.rs", "eval_builtin_module_call", '&format!("wrapper:{module}"), member')):
        s = (dest / file).read_text()
        i = s.index("fn " + method + "(")
        anchor = s[i:s.index("{", i)+1]
        replace(dest, file, anchor, anchor + f"\n    let _op = crate::operation::Operation::enter({args});")


def count(source, path, mode, reference, prefix="callcost"):
    from segments_bench import observation
    binary = BUILD / f"{prefix}-{source}-probe"
    rows = observation(binary, path, mode, reference, b"probe ")
    phases, operations = {}, {}
    for line in rows:
        _, n, entry = line.decode().split(maxsplit=2)
        family, item = entry.split(".", 1)
        name, i = item.rsplit("/", 1)
        if family == "phase":
            assert 0 < int(i) <= len(GROUPS)
            phases.setdefault(GROUPS[int(i) - 1], {})[name] = int(n)
        else:
            assert int(i) == 0
            operations.setdefault(name, {})[family] = int(n)
    return dict(operations=operations, phases=phases)


if __name__ == "__main__":
    instrument(sys.argv[1])
