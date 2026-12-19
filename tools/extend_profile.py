"""Keep the exclusive region clocks out of the comparison executable."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "extend-profile-src"


def region(file, method, index):
    path = dest / file
    s = path.read_text()
    marker = "fn " + method + "("
    assert s.count(marker) == 1, method
    pos = s.index("{", s.index(marker)) + 1
    path.write_text(s[:pos] + f"let _region = crate::Region::enter({index});" + s[pos:])


if __name__ == "__main__":
    shutil.copytree(BUILD / "output-src", dest, dirs_exist_ok=True)
    region("eval/modules.rs", "apply_extends", 0)
    region("eval/mod.rs", "rewrite_nodes_scoped", 1)
    region("selector/mod.rs", "expand_extensions", 2)
    region("eval/mod.rs", "extend_selector_list", 3)
    region("selector/mod.rs", "extend_selectors", 4)
    region("selector/mod.rs", "extend_list_batch", 5)
    region("selector/mod.rs", "extend_to_fixpoint_inner", 6)
    region("selector/mod.rs", "trim_breaks", 7)
    region("eval/mod.rs", "first_media_error", 8)
    replace(dest, "framework.rs", "let css = run();", """let start=std::time::Instant::now();
    let css = run();
    eprintln!("REGIONS [{},{:?},{:?}]", start.elapsed().as_nanos(), STAGES.get(), CALLS.get());""")
    with (dest / "framework.rs").open("a") as f:
        f.write((ROOT / "extend/timers.rs").read_text())
