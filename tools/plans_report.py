"""Replay plan coverage, guard checks and both full-compile comparisons."""
from argparse import ArgumentParser
import json
from math import isclose
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
MODES = ("off", "function", "mixin", "all")
STYLES = ("expanded", "compressed")


def report(folder):
    def load(suffix):
        return json.loads((folder / f"plans{suffix}.json").read_text())

    spec = load("-spec")
    timed = load("-timed-spec")
    assert spec["engines"] == ["base", *MODES] and not timed["differences"]
    assert timed == {**spec, "differences": []}
    assert all(sum(v.values()) == spec["cases"] for v in spec["base"].values())
    known = load("-overflow")
    assert known["version"] == "1.104.1"
    changes = {}
    for d in spec["differences"]:
        assert d["kind"] == "overflow" and d["case"] in known["results"]
        changes.setdefault(d["mode"], []).append({k: v for k, v in d.items() if k != "mode"})
    assert all(changes.get(mode) == changes.get("off") for mode in MODES)
    print(spec["cases"], "cases per style, no timed differences,", len(changes.get("off", [])),
          "overflow position changes per mode across styles at -O")
    d = load("-counts")
    assert d["errors"]["version"] == "1.104.1"
    for err, prior in zip(d["errors"]["dart"], d["errors"]["baseline"], strict=True):
        assert json.dumps(err[0]) in prior and "line: 0, col: 0" in prior
    for style in STYLES:
        for name, styles in d["cases"].items():
            modes = styles[style]
            assert list(modes) == list(MODES)
            for mode, counts in modes.items():
                for key in counts:
                    if key.startswith("render."):
                        assert mode in ("function", "all")
                    if key.startswith(("each.", "row.", "retry.")):
                        assert mode in ("mixin", "all")
            off, both = modes["off"], modes["all"]
            if name in ("bootstrap", "fontawesome", "large"):
                assert all(row == off for row in modes.values())
            if name == "bulma":
                assert off["function.buildHslaString/2"] == both["render.buildHslaString/2"] == 1159
                assert off["mixin.register-vars/1"] == both["each.register-vars/1"] + 1 == 447
                assert both["mixin.register-vars/1"] == 1 and both["row.register-vars/4"] == 2186
                assert modes["function"]["render.buildHslaString/2"] == 1159
                assert modes["mixin"]["each.register-vars/1"] == 446
                digits = {k: n for k, n in both.items()
                          if k.startswith("quoted-") and k.endswith(".bulmaStringToNumber/1")}
                assert len(digits) == 21
                assert sum(digits.values()) == both["string.bulmaStringToNumber/1"] == 1674
                assert both["function.bulmaStringToNumber/1"] == 1674
                print(style, "bulmaStringToNumber", sum(digits.values()), "calls,", len(digits), "inputs")
            if name == "plans_guard":
                assert both["retry.batch/1"] == both["retry.batch/0"] == 1
                assert both["render.compose/2"] == both["render.compose/3"] == 1
                assert both["function.wrap/2"] == both["mixin.write/3"] == 2
            if name == "plans_each":
                assert both["row.batch/3"] == 2048 and both["each.batch/1"] == 256
            if name == "plans_compose":
                assert both["render.compose/2"] == both["render.compose/3"] == 1024
    print(d["inputs"], "CSS inputs per style")
    runs = []
    builds = set()
    for suffix in ("", "-confirm"):
        data = load(suffix)
        builds.add((data["sasso"], data["rustc"], data["model"]))
        rows = {}
        for r in data["measurements"]:
            key = r["case"], r["variant"]
            assert key not in rows and key[0] in d["cases"]
            assert len(r["stock_us"]) == len(r["candidate_us"]) == 2 * data["rounds"] > 0
            ratio = median(r["stock_us"]) / median(r["candidate_us"])
            assert isclose(ratio, r["speedup"])
            old, new = r["instructions"]
            assert min(old, new) > 0
            rows[key] = ratio, 100 * (new / old - 1)
        runs.append(rows)
    first, second = runs
    expected = {(n, "combined") for n in d["cases"] if n != "plans_guard"}
    expected.update((n, v) for n in ("bootstrap", "bulma") for v in ("overhead", *MODES[1:]))
    assert set(first) == expected and list(first) == list(reversed(second)) and len(builds) == 1
    print("Input           Variant    Wall ratio         User instructions")
    for name, mode in first:
        a, x = first[name, mode]
        b, y = second[name, mode]
        print(f"{name:15} {mode:10} {a:5.3f} / {b:5.3f}    {x:+7.3f}% / {y:+7.3f}%")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/plans")
    report(parser.parse_args().folder)
