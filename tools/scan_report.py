"""Validate iteration accounting, fallback behavior and the full compile measurements."""
from argparse import ArgumentParser
import json
from pathlib import Path
from statistics import median
from shades_report import pair

ROOT = Path(__file__).resolve().parents[1]
MODES = ("off", "eager", "lazy", "rows")
FRAMEWORKS = ("bootstrap", "bulma", "fontawesome", "large")
WORK = tuple("scan_" + key for key in ("skip", "mixed", "enter", "short", "wide", "observed"))


def counters(data, matrix):
    assert data["inputs"] == 148 and data["errors"]["version"] == "1.104.1"
    a, b = data["errors"]["dart"]
    assert a == b and min(a[1:]) > 0
    assert matrix["combinations"] == 72
    print("Input             Scanned   Reused    Bound   Skipped    Fallback")
    for name, styles in {**data["cases"], "matrix": matrix["styles"]}.items():
        assert styles["expanded"] == styles["compressed"]
        modes = styles["expanded"]
        assert set(modes) == set(MODES)
        off = modes["off"]

        def branches(row):
            return row.get("contrast.then/0", 0) + row.get("contrast.else/0", 0)

        for mode, row in modes.items():
            def count(k):
                return row.get(f"scan.{k}/0", 0)

            scanned = count("compute") + count("reuse")
            assert scanned == count("enter") + count("skip")
            assert scanned + branches(row) == branches(off)
            assert count("enter") + row.get("contrast.enter/0", 0) == off.get("contrast.enter/0", 0)
            assert count("bind") == (scanned if mode == "eager" else count("enter"))
            assert row["whole.scope/0"] == off["whole.scope/0"]
            if mode != "rows":
                assert not count("reuse")
                continue
            print(f"{name:16} {scanned:8} {count('reuse'):8} {count('bind'):8} "
                  f"{count('skip'):8} {branches(row):11}")
            if name == "bulma":
                assert (count("plan"), scanned, count("reuse"), count("skip")) == (441, 9122, 8681, 7523)
                assert off["whole.expr/0"] - row["whole.expr/0"] == 4 * scanned
            if name in ("bootstrap", "large", "fontawesome", "scan_outer"):
                assert not count("plan")
            if name == "scan_observed":
                assert count("guard") == 50 and not scanned
            if name == "scan_wide":
                assert scanned == 975 and not count("reuse")
            if name == "scan_function":
                assert count("reset") == 10 and not count("reuse")
            if name == "scan_nested":
                assert count("reset") > count("plan")
            if name == "matrix":
                assert branches(off) == 1080 and count("reset") == 108


def report(folder):
    def load(suffix):
        return json.loads((folder / f"scan{suffix}.json").read_text())

    counters(load("-counts"), load("-matrix"))
    specs = [load(s) for s in ("-spec", "-timed-spec")]
    for spec in specs:
        assert spec["engines"] == ["base", *MODES] and spec["pin"] == specs[0]["pin"]
        assert all(sum(v.values()) == spec["cases"] == 13841 for v in spec["base"].values())
        assert not spec["differences"]
    main = {(name, "rows") for name in FRAMEWORKS}
    main.update(("bulma", m) for m in MODES)
    main.update((name, m) for name in WORK for m in ("lazy", "rows"))
    paired = {(name, "rows") for name in (*FRAMEWORKS[:2], *WORK)}
    paired.update(("bulma", m) for m in MODES[1:])
    builds = set()
    control = {(n, "rows") for n in FRAMEWORKS}
    styles = {(n, s) for n in FRAMEWORKS[:2] for s in ("expanded", "compressed")}
    for group, expected in (("", main), ("-paired", paired), ("-control", control), ("-styles", styles)):
        runs = [load(group + s) for s in ("", "-confirm")]
        builds.update((r["sasso"], r["rustc"]) for r in runs)
        first, second = map(pair, runs)
        assert set(first) == expected and list(first) == list(reversed(second))
        print(group or "vs experiment 35", "wall and instruction change on CPUs", *(r["cpu"] for r in runs))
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
    for suffix in ("", "-confirm"):
        data = load("-cycles-long" + suffix)
        builds.add((data["pin"], data["rustc"]))
        assert data["iterations"] == 12
        a, b = (data["cases"]["bulma"][k] for k in ("previous", "rows"))
        assert len(a) == len(b) == 2 * data["rounds"]
        for metric in ("us", "cycles", "instructions"):
            ratios = [old[metric] / new[metric] for old, new in zip(a, b, strict=True)]
            ratio = median(r[metric] for r in a) / median(r[metric] for r in b)
            print(data["cpu"], "long bulma", metric, f"{ratio:.3f}x, {100 / ratio - 100:+.3f}%,",
                  f"paired median {median(ratios):.3f}x, {sum(r > 1 for r in ratios)}/{len(a)} wins")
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
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/scan")
    report(parser.parse_args().folder)
