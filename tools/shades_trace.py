"""Record only the equality pattern of validated HSL calls, in execution order."""
import json
import shutil
import subprocess as sp
import sys
from builtin_source import BUILD, replace
from shades_bench import OLD, WORK, compare, inputs, run


def prepare():
    dest = BUILD / "shades-trace-src"
    shutil.copytree(BUILD / "shades-src", dest, dirs_exist_ok=True)
    # Keep trace output out of the benchmark executables. Only count
    # successfully constructed colors, exactly where a cache would admit them.
    replace(dest, "eval/shades.rs", "let value = build()?;", """let value = build()?;
        eprintln!("HSL {:016x} {:016x} {:016x} {}", key.0, key.1, key.2, key.3);""")
    replace(dest, "eval/shades.rs", "put(table, key, c.clone());", "let _ = c;")


def capture():
    paths = inputs()
    traces = {}
    for name in ("bulma", *WORK):
        path = paths[name]
        css, _ = run(OLD, path, "bounded")
        p = sp.run([BUILD / "shades-trace", "hsl", path, "0"], check=True, capture_output=True)
        compare(path, "traced", css, p.stdout.split(b"\n", 1)[1])
        ids = {}
        trace = [ids.setdefault(key, len(ids)) for key in p.stderr.splitlines() if key.startswith(b"HSL ")]
        traces[name] = trace
        print(name, len(trace), "calls,", len(ids), "distinct inputs")
    (BUILD / "shades-trace.json").write_text(json.dumps(traces, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    if sys.argv[1:] == ["--prepare"]:
        prepare()
    else:
        capture()
