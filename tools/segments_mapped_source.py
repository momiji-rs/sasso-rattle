"""Build debug map observers with per-compilation selector assertion tables."""
import re
import shutil
import sys
from builtin_source import BUILD, ROOT

label = sys.argv[1]
sources = {"adaptive": "adaptive", "chroma": "chroma", "units": "units", "truth": "truth", "chains": "chains", "passargs": "passargs",
           "writeidx": "writeidx", "callcost": "callcost", "reads": "reads", "coverage-names": "coverage-names", "coverage": "coverage", "prune": "prune",
           "leaf": "leaf", "utility": "utility", "splice": "splice", "arg-scratch": "arg-scratch",
           "arguments": "arguments", "owned": "tailguard", "candidate": "segments",
           "finish-reuse": "finish-reuse", "finish-direct": "finish-direct"}
sources.update({f"branch-{m}": f"branch-{m}" for m in ("literal", "direct", "jump", "both")})
name = label if sources[label] == label else f"segments-{label}"
dest = BUILD / f"{name}-maps-src"
shutil.copytree(BUILD / (sources[label] + "-src"), dest, dirs_exist_ok=True)
file = dest / "selector/mod.rs"
text = file.read_text()
# The pinned debug verifier keeps selectors in thread-local hash maps.
# Their allocations (including Rc backing storage) belong to the arena.
# Detach and drop both maps while that arena is still live. A clear()
# alone would leave their bucket storage dangling at thread teardown.
for kind in ("Complex", "Simple"):
    name = "SEEN_" + kind.upper()
    block = f"""    thread_local! {{
        static SEEN: std::cell::RefCell<FxHashMap<String, {kind}>> =
            std::cell::RefCell::new(FxHashMap::default());
    }}
"""
    assert text.count(block + "    SEEN.with(") == 1
    text = text.replace(block + "    SEEN.with(", f"    {name}.with(")
    text += "\n#[cfg(debug_assertions)]\n" + block.replace("static SEEN:", f"static {name}:")
text += """
#[cfg(debug_assertions)]
pub(crate) fn drop_debug_tables() {
    SEEN_COMPLEX.with(|s| drop(s.take()));
    SEEN_SIMPLE.with(|s| drop(s.take()));
}
"""
file.write_text(text)
anchor = "    let outermost = arena::leave_no_reset();"
file = dest / "framework.rs"
text = file.read_text()
assert text.count(anchor) == 2
text = text.replace(anchor, "    #[cfg(debug_assertions)] selector::drop_debug_tables();\n" + anchor)
text, count = re.subn(r"(?ms)^fn main\(\) \{.*?^\}", lambda _: (ROOT / "segments/maps.rs").read_text(), text)
assert count == 1
file.write_text(text)
