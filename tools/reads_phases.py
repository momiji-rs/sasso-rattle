"""Attribute explicit Value clones to the innermost phase of experiment 47."""
from collections import Counter
import shutil
import sys

from audit_source import GROUPS
from builtin_source import replace
from reads_bench import BIN, BUILD, ROOT, inputs, observation, run, save


def instrument(source="coverage-names", label="reads"):
    dest = BUILD / f"{label}-phase-src"
    shutil.copytree(BUILD / f"audit-{source}-meter-src", dest, dirs_exist_ok=True)
    replace(dest, "framework.rs", "let css = run(); report_traffic();", "let css = run();")
    replace(dest, "value.rs", "#[derive(Debug, Clone, PartialEq)]\npub(crate) enum Value",
            "#[derive(Debug, PartialEq)]\npub(crate) enum Value")
    # Only the type classifier is needed from the separate read observer.
    probe = (ROOT / "reads/probe.rs").read_text()
    kind = probe[probe.index("pub(crate) fn kind("):probe.index("pub(crate) fn cloned(")]
    driver = dest / "framework.rs"
    driver.write_text(driver.read_text().split("fn report_traffic() {")[0] +
                      "mod reads_probe { use crate::value::Value;\n" + kind + "}\n")
    clone = (ROOT / "values/census.rs").read_text().replace(
        'crate::probe("clone", self.type_name(), 0);',
        'crate::probe("phase", crate::reads_probe::kind(self), crate::OWNER.get());')
    with (dest / "value.rs").open("a") as out:
        out.write(clone)


def check():
    files = inputs()
    data = {}
    for name in ("bootstrap", "bulma", "fontawesome", "large"):
        path = files[name]
        data[name] = {}
        for style, mode in (("expanded", "stream"), ("compressed", "stream-c")):
            reference = run(BIN["names"], path, mode)
            lines = observation(BUILD / "reads-phase", path, mode, reference, b"probe ")
            rows = {}
            for line in lines:
                _, n, key = line.decode().split()
                value, index = key.removeprefix("phase.").split("/")
                assert 0 < int(index) <= len(GROUPS)
                rows.setdefault(GROUPS[int(index) - 1], {})[value] = int(n)
            data[name][style] = rows
        print(name, Counter({k: sum(v.values()) for k, v in rows.items()}).most_common(6))
    save("phases", data)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    if sys.argv[1:] == ["--instrument"]:
        instrument()
    else:
        check()
