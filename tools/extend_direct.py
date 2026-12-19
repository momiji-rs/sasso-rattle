"""Follow-up executable for rules created after all local registrations."""
import shutil

from builtin_source import BUILD, ROOT, replace

dest = BUILD / "extend-direct-src"
sel = "selector/mod.rs"


def patch(old, new):
    replace(dest, sel, old, new)


if __name__ == "__main__":
    shutil.copytree(BUILD / "extend-src", dest, dirs_exist_ok=True)
    with (dest / sel).open("a") as file:
        file.write((ROOT / "extend/direct.rs").read_text())
    patch('"both" => 7,', '"both" => 7, "direct" => 15,')
    patch("    memo: Memo,", "    memo: Memo,\n    spans: OnceCell<Option<Spans>>,")
    patch("        memo: Memo::default(),", "        memo: Memo::default(),\n        spans: OnceCell::new(),")
    patch("original, original_breaks, &all_orig, Some(scope), registry, order",
          "original, original_breaks, &all_orig, Some(scope), plan.direct_store(original), order")
    patch('eprintln!("EXTEND {:?}", METRICS.get());',
          'eprintln!("EXTEND {:?}", METRICS.get()); eprintln!("DIRECT {}", DIRECT.get());')
    (dest / "framework.rs").touch()
