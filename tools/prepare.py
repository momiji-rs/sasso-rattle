"""Extract unchanged kernels and collect their arguments from a pinned Sass build."""
import io
import os
import re
from pathlib import Path
import subprocess as sp
import tarfile
import tempfile

PIN = "e7d331a41739d2db008e5f58fa3f92bb03ccae2a"
ROOT = Path(__file__).resolve().parents[1]
SASSO = Path(os.getenv("SASSO_DIR", ROOT.parent / "sasso")).resolve()
BUILD = ROOT / "build"
KERNELS = ROOT / "replay/src/kernels.rs"


def function(source, name):
    # Only top-level functions from this pinned, rustfmt-formatted revision.
    start = source.index("fn " + name + "(")
    return source[start:source.index("\n}", start) + 2]


def extract(src):
    sm = (src / "sourcemap.rs").read_text()
    value = (src / "value.rs").read_text()
    ryu = (src / "ryu.rs").read_text().split("#[cfg(test)]")[0]
    ryu = ryu.replace('include!("ryu_tables.rs");', (src / "ryu_tables.rs").read_text())
    parts = [
        "// Generated from sasso-core " + PIN + " (MIT OR Apache-2.0).",
        "pub(crate) " + function((src / "eval/mod.rs").read_text(), "canonical_plain"),
        function(value, "is_private_use"),
        "pub(crate) " + function(value, "push_unquoted"),
        next(s for s in sm.splitlines() if s.startswith("const B64:")),
        "pub(crate) " + function(sm, "vlq_encode"),
        "pub(crate) mod ryu {\n" + ryu + "\n}",
    ]
    KERNELS.write_text("\n\n".join(parts) + "\n")

    # Keep this binary separate so the first experiment's code layout is unchanged.
    functions = ["push_num", "push_i64", "push_ecma_shortest", "expand_exponent",
                 "round_decimal_in_place", "carry_one", "trim_fraction_in_place",
                 "push_unit_escaped"]
    numeric = [parts[0], parts[-1]]
    for name in functions:
        prefix = "pub(crate) " if name in ("push_num", "push_unit_escaped") else ""
        body = function(value, name).replace("crate::ryu::", "ryu::")
        if name == "round_decimal_in_place":
            test = """if out.len() - dot - 1 > 10 {
        let round_up = out.as_bytes()[dot + 11] >= b'5';"""
            if body.count(test) != 1:
                raise ValueError("rounding decision changed")
            proved = "if let Some(round_up) = rounding::plan(&out.as_bytes()[dot + 1..]) {"
            numeric.extend(['#[cfg(feature = "proved_rounding")]', body.replace(test, proved),
                            '#[cfg(not(feature = "proved_rounding"))]'])
        numeric.append(prefix + body)
    (ROOT / "numbers/src/kernels.rs").write_text("\n\n".join(numeric) + "\n")


def layout(src):
    """Compare the isolated types covered by sasso's AST size guards."""
    def definitions(module, *names):
        text = (src / (module + ".rs")).read_text()
        types = re.findall(r"^pub(?:\(crate\))? (?:struct|enum) [^\n]+\{.*?^\}", text, re.M | re.S)
        selected = [t for t in types if not names or t.split()[2] in names]
        if not selected or (names and len(selected) != len(names)):
            raise ValueError(f"missing layout definitions in {module}")
        return "\n".join(selected)

    types = re.findall(r"size_of::<(\w+)>\(\) <=", (src / "ast.rs").read_text())
    lines = [
        "// Isolated sasso-core type definitions, generated from " + PIN,
        "#![allow(dead_code)]",
        "use std::rc::Rc;",
        "mod scanner {", definitions("scanner", "Pos"), "}",
        "use scanner::Pos;",
        # Fun only occurs behind a shared reference in Dispatch.
        "mod builtins { struct Fun;", definitions("builtins/mod", "Dispatch"), "}",
        definitions("value", "Color", "ModernColor", "ColorSpace", "ListSep"),
        definitions("ast"),
        "fn main() {",
    ]
    for typ in types + ["Vec<u8>", "String", "Rc<str>", "Option<Rc<str>>", "Color"]:
        lines.append(f'    println!("{typ} {{}}", std::mem::size_of::<{typ}>());')
    lines.append("}")
    path = ROOT / "layout/src/main.rs"
    path.parent.mkdir(exist_ok=True)
    path.write_text("\n".join(lines) + "\n")


def instrument(src):
    # String payloads have a byte length, so embedded line breaks and NULs survive.
    for file, name, hook in [
        ("eval/mod", "canonical_plain", 'print!("s{}\\n{}", s.len(), s);'),
        ("value", "push_unquoted", 'assert!(!compressed); print!("u{}\\n{}", text.len(), text);'),
        ("sourcemap", "vlq_encode", 'println!("v{}", value);'),
        ("ryu", "format64", 'println!("r{}", f.to_bits());'),
    ]:
        path = src / (file + ".rs")
        source = path.read_text()
        body = function(source, name)
        path.write_text(source.replace(body, body.replace("{", "{\n    " + hook, 1), 1))

    # Observe the finite, simple-unit path of Number::write_css, after calc() exits.
    path = src / "value.rs"
    source = path.read_text()
    site = "push_num(out, self.value, compressed);\n        push_unit_escaped(out, self.unit());"
    if source.count(site) != 1:
        raise ValueError("Number::write_css changed")
    capture_number = r'''
        let offset = out.len();
        __SITE__
        assert!(!compressed);
        let unit = self.unit();
        print!("n{} {}\n{}e{}\n{}", self.value.to_bits(), unit.len(), unit,
               out.len() - offset, &out[offset..]);'''
    path.write_text(source.replace(site, capture_number.replace("__SITE__", site)))


def capture(driver, group, files):
    stream = io.BytesIO(b"".join(sp.check_output([driver, f]) for f in files))
    data = {key: bytearray() for key in "suvrne"}
    while header := stream.readline():
        key = chr(header[0])
        data[key].extend(header[1:])
        if key in "sune":
            size = int(header[1:].split()[-1])
            payload = stream.read(size)
            if len(payload) != size:
                raise ValueError("truncated capture")
            data[key].extend(payload)
    for key, payload in data.items():
        if not payload:
            raise ValueError(f"empty capture for {group}/{key}")
        (BUILD / f"{group}.{key}").write_bytes(payload)


def main():
    BUILD.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        tree = Path(tmp)
        archive = sp.check_output([
            "git", "-C", SASSO, "archive", PIN, "core/src",
            "bench/corpus/generated/large.scss", "bench/corpus/gate",
        ])
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(tree, filter="data")
        src = tree / "core/src"
        extract(src)
        layout(src)
        instrument(src)
        env = dict(os.environ, CARGO_MANIFEST_DIR=str(src.parent), CARGO_PKG_VERSION="0.23.3")
        rustc = [os.getenv("RUSTC", "rustc"), "--edition=2021", "-Cpanic=abort"]
        lib = tree / "libsasso_core.rlib"
        # This compiler only collects inputs, and is never timed.
        sp.run([*rustc, "--crate-type=rlib", "--crate-name=sasso_core",
                "-Copt-level=2", src / "lib.rs", "-o", lib], env=env, check=True)
        driver = tree / "capture"
        sp.run([*rustc, ROOT / "tools/capture.rs", "--extern", f"sasso_core={lib}",
                "-o", driver], check=True)
        corpus = tree / "bench/corpus"
        capture(driver, "large", [corpus / "generated/large.scss"])
        capture(driver, "gate", sorted((corpus / "gate").glob("*.scss")))
    (BUILD / "sasso.commit").write_text(PIN + "\n")
    print("Captured large.scss and gate/*.scss from", PIN)


if __name__ == "__main__":
    main()
