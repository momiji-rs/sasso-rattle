"""Count evaluation entries by the innermost active Sass function or mixin."""
from collections import Counter
import shutil
import sys

from audit_inputs import CASES, compare, run
from builtin_source import BUILD, ROOT, replace
from profile32 import SOURCES, VERSIONS, inputs, save


def instrument(source):
    dest = BUILD / f"profile32-{source}-src"
    shutil.copytree(BUILD / f"{source}-src", dest, dirs_exist_ok=True)
    shutil.copy(ROOT / "profile32/owner.rs", dest / "owner.rs")
    with (dest / "framework.rs").open("a") as f:
        f.write("\nmod owner;\n")
    anchor = "fn eval_expr_inner(&mut self, expr: &Expr) -> Result<Value, Error> {"
    replace(dest, "eval/expr.rs", anchor, anchor + "\n        crate::owner::expr(expr);")
    file = "eval/control_flow.rs"
    for method, var, label in (("call_function", "func", "fn"), ("run_mixin", "mixin", "mixin")):
        text = (dest / file).read_text()
        start = text.index(f"fn {method}(")
        signature = text[start:text.index("{", start) + 1]
        replace(dest, file, signature, signature +
                f'\n        let owner = crate::owner::Frame::enter("{label}", &{var}.def.name);')
        enter = f"let saved_env = self.enter_callable({var});"
        replace(dest, file, enter, "owner.body(); " + enter)
    for ref_file, label in (("eval/meta.rs", "fn_ref"), (file, "mixin_ref")):
        anchor = "let saved_env = self.enter_callable(&callable);"
        replace(dest, ref_file, anchor,
                f'let owner = crate::owner::Frame::enter("{label}", &callable.def.name); owner.body(); ' + anchor)


def observe(version, path, suffix, versions=VERSIONS, sources=SOURCES):
    binary, mode = versions[version]
    css, log = run(binary, path, mode + suffix)
    output, raw = run(BUILD / f"profile32-{sources[version]}-owners", path, mode + suffix)
    compare(path, "observer CSS", css, output)
    compare(path, "observer stderr", log, b"".join(
        s for s in raw.splitlines(keepends=True) if not s.startswith(b"probe ")))
    owners = {}
    for line in raw.decode().splitlines():
        if not line.startswith("probe "):
            continue
        _, n, key = line.split(maxsplit=2)
        event, phase = key.rsplit("/", 1)
        name, field = event.split(".", 1)
        if name in ("body", "frame"):
            owners.setdefault(field, {})[name] = int(n)
        else:
            category = ("args", "body_expr", "outside")[int(phase)]
            hist = owners.setdefault(name, {}).setdefault(category, Counter())
            hist[field] += int(n)
    return owners


def check():
    files = inputs()
    data = {}
    for name in CASES:
        styles = {}
        for style, suffix in (("expanded", ""), ("compressed", "-c")):
            styles[style] = {v: observe(v, files[name], suffix) for v in VERSIONS}
        assert styles["expanded"] == styles["compressed"], name
        data[name] = styles["expanded"]
        print(name, len(data[name]["after"]), "labels", flush=True)
    save("owners", data)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    if len(sys.argv) == 2 and sys.argv[1] in SOURCES.values():
        instrument(sys.argv[1])
    else:
        check()
