"""Compare site-local lookup and color caches with the experiment 20 directory."""
import json
import os

from directory_bench import DIRECTORY, arguments, compare, inputs as previous, measure, probes, run, timed
from prepare import BUILD, ROOT
from reuse_spec import MODES
from storage_bench import STOCK, verify

BIN = BUILD / "reuse-run"
PROFILE = BUILD / "reuse-profile"
MATRIX = {
    "bootstrap": MODES[1:], "bulma": MODES[1:], "fontawesome": ("all",),
    "large": ("all",), "last_literal": ("small",), "last_variable": ("dynamic", "recent"),
    "alternating": ("dynamic", "recent"), "first_variable": ("dynamic", "recent"), "missing": ("dynamic", "recent"),
    "cycle8": ("dynamic", "recent"), "cycle9": ("dynamic", "recent"),
    "channel_fixed": ("channel",), "channel_change": ("channel",),
}


def inputs():
    paths = previous()
    paths["reuse_guards"] = ROOT / "reuse/guards.scss"
    table = ", ".join(f"k{i}: {i}" for i in range(31))
    for name, key in (("last_literal", "k30"), ("last_variable", "k30"), ("first_variable", "k0"),
                      ("alternating", "k#{29 + $i % 2}"), ("missing", "absent"),
                      ("cycle8", "k#{23 + $i % 8}"), ("cycle9", "k#{22 + $i % 9}")):
        path = BUILD / f"reuse-{name}.scss"
        call = "map.get($m, k30)" if name == "last_literal" else "map.get($m, $key)"
        if name == "missing":
            call = "map.has-key($m, $key)"
        path.write_text(f"""@use "sass:map";
$m: ({table});
$value: null;
@for $i from 1 through 4096 {{
  $key: {key};
  $value: {call};
}}
.summary {{ value: $value; }}
""")
        paths[name] = path
    for name in ("channel_fixed", "channel_change"):
        path = BUILD / f"reuse-{name}.scss"
        change = "$c: rgb($i % 255, 27, 240);" if name == "channel_change" else ""
        path.write_text(f"""@use "sass:color";
$c: #b53193;
$value: null;
@for $i from 1 through 4096 {{
  {change}
  $value: color.channel($c, "lightness", $space: oklch);
}}
.summary {{ value: $value; }}
""")
        paths[name] = path
    return paths


def check(paths):
    verify(paths, {})
    rows = {}
    for name, path in paths.items():
        for suffix in ("", "-c"):
            css, log = run(DIRECTORY, path, "expand" + suffix)
            stock, stderr = run(STOCK, path, "compile" + suffix)
            compare(path, "directory", stock, css)
            compare(path, "directory stderr", stderr, log)
            for mode in MODES:
                out, diagnostics = run(BIN, path, mode + suffix)
                compare(path, mode, css, out)
                compare(path, mode + " stderr", log, diagnostics)
            if not suffix and name in (*MATRIX, "reuse_guards", "outer_write", "branch"):
                row = {"profile": probes(path, PROFILE, "expand", css),
                       "all": probes(path, BIN, "audit-all", css),
                       "recent": probes(path, BIN, "audit-recent", css)}
                rows[name] = row
                print(name, row["all"], flush=True)
    for name, event in (("last_literal", "fixed-hit.get"), ("last_variable", "hit.get"),
                        ("first_variable", "hit.get"), ("missing", "hit.has-key"),
                        ("channel_fixed", "hit.channel")):
        assert rows[name]["all"][event + "/0"] == 4095
    assert rows["alternating"]["all"]["miss.get/0"] == 4096
    assert rows["alternating"]["profile"]["recent.get/0"] == 4094
    assert rows["alternating"]["recent"]["hit.get/0"] == 4094
    assert rows["cycle8"]["recent"]["hit.get/0"] == 4088
    assert rows["cycle9"]["recent"]["miss.get/0"] == 4096
    assert rows["channel_change"]["all"]["miss.channel/0"] == 4096
    (BUILD / "reuse-counts.json").write_text(json.dumps(rows, indent=2, sort_keys=True) + "\n")
    print(f"Verified {len(paths)} inputs in both styles and {len(MODES)} modes.")


def cases(confirm):
    for name in reversed(MATRIX) if confirm else MATRIX:
        modes = MATRIX[name]
        for mode in reversed(modes) if confirm else modes:
            yield mode, name, (BIN, "base"), (BIN, mode)
        yield "vs_directory", name, (DIRECTORY, "expand"), (BIN, "all")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        confirm = os.getenv("REUSE_CONFIRM") == "1"
        measure(args, paths, cases(confirm), "reuse-confirm.json" if confirm else "reuse.json", timed)
    else:
        check(paths)
