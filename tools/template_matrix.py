"""Differential checks for ordinary and fallback template paths."""
import json
from pathlib import Path
import subprocess as sp
import tempfile

from template_bench import BUILD, ROOT, ENGINES, HYBRID, STOCK, compare, run

VALUES = ['"simple"', '"item text"', '""', '"月"', '"\\e000 a"', '"a\\a b"', "null", "false", "true",
          "12.5px", "0.4", "-3%", "red", "#123456", "rgb(12 32 62 / 0.5)", "1px 2px", "(1, 2)", "[a, b]"]


def exercise(folder, engines=None):
    path = folder / "matrix.scss"
    (folder / "_settings.scss").write_bytes((ROOT / "templates/_settings.scss").read_bytes())
    (folder / "_theme.scss").write_text('@forward "settings" as ui-*;')
    declarations = ['@use "theme" as t;', '@use "settings" as s;', """
@function tag($a, $b) { @return "--#{t.$ui-prefix}-#{$a}-#{$b}"; }
@function token($one, $two: "default") {
  $label: tag($one, $two);
  @return var(#{$label});
}
@function swapped($one, $two) {
  $label: tag($two, $one);
  @return var(#{$label});
}
@function dyn($x) { @return tag($x, "t"); }
"""]
    for i, v in enumerate(VALUES):
        declarations.append(f's.$prefix: "p{i}";')
        for j, w in enumerate(VALUES):
            declarations.append(f".r{i}-{j} {{ x: token({v}, {w}); y: swapped({v}, {w});"
                                f" z: dyn({w}); d: token({v}); }}")
    path.write_text("\n".join(declarations))
    styles, = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", path]))
    for mode, oracle in zip(("compile", "compile-c"), styles, strict=True):
        expected, diagnostics = run(STOCK, path, mode)
        compare(path, "Dart Sass", oracle.encode(), expected)
        for label, binary in (engines or {"hybrid": HYBRID, **ENGINES}).items():
            css, stderr = run(binary, path, mode)
            compare(path, label, expected, css)
            compare(path, label + " stderr", diagnostics, stderr)
    print(f"Checked {len(VALUES)**2} pairs against Dart Sass and stock sasso in both styles.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=BUILD) as tmp:
        exercise(Path(tmp))
