"""Prepare a stand-alone parser experiment from the fixed sasso revision."""
import io
import re
import shutil
import tarfile
import tempfile
import subprocess as sp
from pathlib import Path
from prepare import ROOT, BUILD, PIN, SASSO, function

DEST = ROOT / "parsebench/src/upstream"


def generate(src):
    DEST.mkdir(parents=True, exist_ok=True)
    # Rust-only control. Rattle and baseline Rust use their own default allocators.
    shutil.copyfile(src / "arena.rs", DEST / "arena.rs")
    for name in ("error", "scanner", "stack", "ast"):
        s = (src / (name + ".rs")).read_text().split("#[cfg(test)]")[0]
        if name == "scanner":
            start = s.index("            if ch == '\\n' {", s.index("fn bump("))
            s = (s[:start] + '            #[cfg(feature = "proved_cursor")]\n'
                 '            { (self.line, self.col) = cursor::advance(self.line, self.col, ch); }\n'
                 '            #[cfg(not(feature = "proved_cursor"))]\n' + s[start:])
        if name == "ast":
            s = s.split("// Compile-time layout guards")[0]
            s = re.sub(r"^pub\(crate\) (?:enum|struct) (?!CallFacts)", r"#[derive(Debug)]\n\g<0>", s, flags=re.M)
        (DEST / (name + ".rs")).write_text(s)
    (DEST / "parser").mkdir(exist_ok=True)
    for f in (src / "parser").glob("*.rs"):
        (DEST / "parser" / f.name).write_text(f.read_text())
    v = (src / "value.rs").read_text()

    def definition(name):
        start = v.index("pub(crate) " + name + " {")
        return "#[derive(Debug)]\n" + v[start:v.index("\n}", start) + 2]

    start = v.index("pub(crate) fn from_hex(")
    parts = ["use std::rc::Rc;", definition("enum ListSep"), definition("struct Color"),
             definition("struct ModernColor"), definition("enum ColorSpace"),
             "impl Color {", v[start:v.index("\n    }", start) + 6], "}",
             function(v, "hex_repr")]
    for name in ["named_color", "serialize_quoted", "serialize_quoted_styled",
                 "push_quoted_styled", "push_quoted_with_styled", "is_private_use"]:
        parts.append("pub(crate) " + function(v, name))
    (DEST / "value.rs").write_text("\n".join(parts))
    css = function((src / "selector/parse.rs").read_text(), "is_css_whitespace")
    (DEST / "selector.rs").write_text("pub(crate) " + css)


if __name__ == "__main__":
    BUILD.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        data = sp.check_output(["git", "-C", SASSO, "archive", PIN, "core/src",
                                "bench/corpus", "tests/fixtures/diagnostics"])
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            tar.extractall(tmp, filter="data")
        generate(Path(tmp) / "core/src")
        inputs = BUILD / "parser-inputs"
        if inputs.exists():
            shutil.rmtree(inputs)
        shutil.copytree(Path(tmp) / "bench/corpus", inputs / "corpus")
        shutil.copytree(Path(tmp) / "tests/fixtures/diagnostics", inputs / "diagnostics")
