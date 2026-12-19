"""Distinguish copying a shared handle from appending bytes directly."""
import shutil
import sys

from builtin_source import BUILD, replace
from reads_bench import BIN, CASES, inputs, observe, run, save


def instrument():
    dest = BUILD / "reads-sharing-src"
    shutil.copytree(BUILD / "reads-probe-src", dest, dirs_exist_ok=True)
    file = "eval/expr.rs"
    replace(dest, file, "|text| s.push_str(text)", '''|text| {
                        crate::probe("consume", "append", 0);
                        s.push_str(text);
                    }''')
    path = dest / file
    s = path.read_text()
    assert s.count("self.use_string(inner, Rc::clone)") == 2
    path.write_text(s.replace("self.use_string(inner, Rc::clone)", '''self.use_string(inner, |text| {
                    crate::probe("consume", "share", 0);
                    Rc::clone(text)
                })'''))
    (dest / "framework.rs").touch()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    if sys.argv[1:] == ["--instrument"]:
        instrument()
    else:
        files = inputs()
        rows = {}
        for name in (*[n for n in CASES if not n.endswith("-c")], "read_bindings", "splice_values", "splice_nested"):
            rows[name] = {}
            for style, suffix in (("expanded", ""), ("compressed", "-c")):
                mode = "stream" + suffix
                path = files[name]
                reference = run(BIN["names"], path, mode)
                details = observe("sharing", path, mode, reference)
                counts = details.get("consume", {})
                assert sum(counts.values()) == details.get("string", {}).get("hit", 0)
                rows[name][style] = counts
            print(name, rows[name], flush=True)
        save("sharing", rows)
