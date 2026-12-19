"""Validate color reuse counts and recalculate the recorded full-compile ratios."""
from argparse import ArgumentParser
import json
from math import isclose
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
MODES = ("off", "hsl", "channels", "all")
FRAMEWORKS = ("bootstrap", "bulma", "fontawesome", "large")
WORK = {"shades_same": (1, 1023), "shades_rotate": (21, 1003),
        "shades_full": (64, 897), "shades_limit": (65, 0), "shades_unique": (1024, 0)}


def counts(data):
    assert data["inputs"] == 138 and data["errors"]["version"] == "1.104.1"
    a, b = data["errors"]["dart"]
    assert a == b and min(a[1:]) > 0
    for name, styles in data["cases"].items():
        assert styles["expanded"] == styles["compressed"]
        modes = styles["expanded"]
        assert set(modes) == set(MODES)
        for mode, row in modes.items():
            initial = {k: n for k, n in row.items() if k.startswith(("total.", "unique."))}
            assert initial == modes["off"]
            if mode != "all":
                assert not any(k.startswith(("shortcut.", "seed.")) for k in row)
            if mode in ("off", "hsl"):
                assert not any(k.startswith("channel.") for k in row)
            if mode != "off":
                assert {k: n for k, n in row.items() if k.startswith("hit.")} == {
                    k: n for k, n in modes["hsl"].items() if k.startswith("hit.")}
        row = modes["all"]
        if name in WORK:
            unique, hits = WORK[name]
            site = f"{name}.scss-11-9/0"
            assert row["total." + site] == 1024 and row["unique." + site] == unique
            assert row.get("hit." + site, 0) == hits
        if name in ("bootstrap", "large", "fontawesome", "shades_shadow"):
            assert not row
        print(name, *(sum(n for k, n in row.items() if k.startswith(f))
                      for f in ("total.", "hit.", "channel.hit/", "shortcut.")))
    bulma = data["cases"]["bulma"]["expanded"]["all"]
    for site, expected in (("298-20", [9261, 147, 8834]), ("272-18", [441, 147, 419])):
        assert [bulma[f"{k}.css-variables.scss-{site}/0"] for k in ("total", "unique", "hit")] == expected
    assert bulma["channel.hit/0"] == 9233 and bulma["channel.miss/0"] == 469
    assert bulma["shortcut.bulmaColorLuminance/0"] == 9066
    assert bulma["seed.bulmaColorLuminance/0"] == 768


def pair(data):
    results = {}
    for row in data["measurements"]:
        key = row["case"], row["variant"]
        assert key not in results
        left, right = row["stock_us"], row["candidate_us"]
        assert len(left) == len(right) == 2 * data["rounds"] > 0
        ratio = median(left) / median(right)
        assert isclose(ratio, row["speedup"])
        a, b = row["instructions"]
        assert min(a, b) > 0
        results[key] = ratio, 100 * (b / a - 1)
    return results


def report(folder):
    def load(suffix):
        return json.loads((folder / f"shades{suffix}.json").read_text())

    counts(load("-counts"))
    pins = set()
    for suffix in ("-spec", "-timed-spec"):
        spec = load(suffix)
        assert spec["engines"] == ["base", *MODES] and not spec["differences"]
        assert all(sum(v.values()) == spec["cases"] == 13841 for v in spec["base"].values())
        pins.add(spec["pin"])
    assert len(pins) == 1
    main = {(n, v) for n in ("bulma", *WORK) for v in MODES[1:]}
    main.update((n, "all") for n in FRAMEWORKS)
    main.update((n, "off") for n in ("bootstrap", "bulma", "shades_unique"))
    builds = set()
    for group, expected in (("", main), ("-control", {(n, "all") for n in FRAMEWORKS}),
                            ("-paired", {(n, "all") for n in (*FRAMEWORKS[:2], *WORK)})):
        runs = [load(group + s) for s in ("", "-confirm")]
        builds.update((r["sasso"], r["rustc"]) for r in runs)
        first, second = map(pair, runs)
        assert set(first) == expected and list(first) == list(reversed(second))
        print(group or "vs experiment 30", "wall and instruction change on CPUs", *(r["cpu"] for r in runs))
        for name, mode in first:
            a, x = first[name, mode]
            b, y = second[name, mode]
            print(f"{name:16} {mode:8} {a:6.3f} / {b:6.3f}   {x:+7.3f}% / {y:+7.3f}%")
    for suffix in ("", "-confirm"):
        data = load("-cycles" + suffix)
        builds.add((data["pin"], data["rustc"]))
        assert data["iterations"] == 2
        for name, modes in data["cases"].items():
            assert set(modes) == {"previous", *MODES}
            assert all(len(v) == 2 * data["rounds"] for v in modes.values())
            for mode in MODES:
                def change(k):
                    return 100 * (median(r[k] for r in modes[mode]) /
                                  median(r[k] for r in modes["previous"]) - 1)
                print(data["cpu"], name, mode, "vs previous, us / cycles / instructions",
                      *(f"{change(k):+.2f}%" for k in ("us", "cycles", "instructions")))
    assert len(builds) == 1
    memory = load("-memory")
    for name, modes in memory["peak_kib"].items():
        assert set(modes) == {"previous", *MODES}
        assert all(len(v) == memory["rounds"] and min(v) > 0 for v in modes.values())
        print(name, "MiB", {k: round(median(v) / 1024, 2) for k, v in modes.items()})


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/shades")
    report(parser.parse_args().folder)
