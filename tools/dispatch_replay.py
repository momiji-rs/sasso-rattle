"""Replay all parser inputs from one full compile in original order."""
import shutil
import sys
from builtin_source import BUILD, ROOT, replace

name = sys.argv[1]
dest = BUILD / f"dispatch-{name}-replay-src"
shutil.copytree(BUILD / f"{name}-src", dest, dirs_exist_ok=True)
anchor = "fn parse_inner(src: &str, plain_css: bool, indented: bool) -> Result<Stylesheet, Error> {"
replace(dest, "parser/mod.rs", anchor, "pub(crate) " + anchor + "\n    crate::capture(src,plain_css,indented);")
replace(dest, "framework.rs", "let css = run();", """
    SOURCES.with(|cell| cell.replace(Some(Vec::new())));
    let _css = run();
    let files = SOURCES.with(|cell| cell.take().unwrap());
    assert!(!files.is_empty());
    let mut hash = std::collections::hash_map::DefaultHasher::new();
    std::hash::Hash::hash(&files, &mut hash);
    let css = format!("{} {} {} {}", files.len(), files.iter().map(|f|f.0.len()).sum::<usize>(),
        replay(&files), std::hash::Hasher::finish(&hash));""")
replace(dest, "framework.rs", "drop(std::hint::black_box(run()));", "std::hint::black_box(replay(&files));")
with (dest / "framework.rs").open("a") as f:
    f.write((ROOT / "dispatch/replay.rs").read_text())
