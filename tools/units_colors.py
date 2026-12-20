"""Measure repeated color inputs above numeric kernels without caching any call."""
import shutil
import sys
from builtin_source import replace
from units_bench import BUILD, ROOT, STOCK, inputs, observation, run, save


def instrument():
    dest = BUILD / "units-colors-src"
    shutil.copytree(BUILD / "units-src", dest, dirs_exist_ok=True)
    anchor = "    special: specialize::Slot,"
    replace(dest, "eval/mod.rs", anchor, anchor + "\n    observed: RefCell<HashMap<Vec<memo::Key>, ()>>,")
    anchor = "            special: Default::default(),"
    replace(dest, "eval/scope.rs", anchor, anchor + "\n            observed: RefCell::default(),")
    file = "eval/control_flow.rs"
    anchor = "        let mut clean = false;"
    replace(dest, file, anchor, "        let group = color_group(func, &evaled);\n" + anchor)
    anchor = "                let r = self.run_fn_body(&func.def.body);"
    replace(dest, file, anchor, """                let start = VISITS.get();
""" + anchor + """
                if let Some(key) = group {
                    crate::probe(key, &func.def.name, VISITS.get() - start);
                }""")
    with (dest / file).open("a") as out:
        out.write("\n" + (ROOT / "units/colors.rs").read_text())
    anchor = "pub(super) fn eval_expr(&mut self, expr: &Expr) -> Result<Value, Error> {"
    replace(dest, "eval/expr.rs", anchor, anchor + "\n        super::control_flow::visit();")
    (dest / "framework.rs").touch()


def check():
    cases = {}
    paths = inputs()
    for name in ("bootstrap", "bulma"):
        path = paths[name]
        cases[name] = {}
        for style, suffix in (("expanded", ""), ("compressed", "-c")):
            ref = run(STOCK, path, "compile" + suffix)
            data = cases[name][style] = {}
            for line in observation(BUILD / "units-colors", path, "stream" + suffix, ref, b"probe "):
                _, n, key = line.decode().split()
                label, name_and_size = key.split(".", 1)
                fn, work = name_and_size.rsplit("/", 1)
                row = data.setdefault(fn, {}).setdefault(label, dict(calls=0, visits=0))
                row["calls"] += int(n)
                row["visits"] += int(n) * int(work)
            print(name, style, data.get("luminance"))
    save("colors", cases)


if __name__ == "__main__":
    if sys.argv[1:] == ["--instrument"]:
        instrument()
    else:
        check()
