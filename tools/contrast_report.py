"""Recalculate paired medians and validate control-flow and differential results."""
from argparse import ArgumentParser
import json
from pathlib import Path
from statistics import median
from shades_report import pair

ROOT = Path(__file__).resolve().parents[1]
MODES = ("off", "branch", "pair", "colors", "all")
FRAMEWORKS = ("bootstrap", "bulma", "fontawesome", "large")
WORK = tuple("contrast_" + s for s in ("skip", "mixed", "enter", "short", "miss"))


def counts(data, matrix):
    assert data["inputs"] == 138 and data["errors"]["version"] == "1.104.1"
    a, b = data["errors"]["dart"]
    assert a == b and min(a[1:]) > 0
    for example in data["boundary"].values():
        assert example["sasso"] != example["dart"] and example["counts"]["contrast.enter/0"] == 1
    assert matrix["loops"] == 144
    rows = {**data["cases"], "matrix": matrix["styles"]}
    for name, styles in rows.items():
        assert styles["expanded"] == styles["compressed"]
        modes = styles["expanded"]
        assert set(modes) == set(MODES)
        for mode, row in modes.items():
            def count(label):
                return row.get(f"contrast.{label}/0", 0)

            hits = count("then") + count("else")
            paired = count("enter") + count("skip")
            assert paired <= hits
            if mode in ("off", "colors"):
                assert not count("plan") and not hits
            if mode == "branch":
                assert not paired
            assert modes["off"]["whole.scope/0"] - row["whole.scope/0"] == hits
            if mode == "pair":
                assert modes["branch"]["whole.expr/0"] - row["whole.expr/0"] == paired
                if name == "bulma":
                    assert (count("plan"), hits, count("enter"), count("skip")) == (441, 9261, 1674, 7587)
                if name in WORK:
                    assert hits + count("fallback") == 1024
                    assert count("enter") == dict(zip(WORK, (0, 512, 1024, 512, 0)))[name]
                    assert count("fallback") == (1024 if name == "contrast_miss" else 0)
                if name == "contrast_shadow":
                    assert not hits and count("fallback") == 3
                if name == "contrast_guards":
                    assert hits == 6 and count("fallback") == 3
                if name == "matrix":
                    assert (count("plan"), hits, paired, count("fallback")) == (108, 112, 28, 212)
                print(name, "fused / paired / fallback", hits, paired, count("fallback"))
            if name == "bulma":
                print(mode, "expr / exec / scope", *(row[f"whole.{k}/0"] for k in ("expr", "exec", "scope")))


def specs(load):
    oracle = load("-overflow")
    assert oracle["version"] == "1.104.1"
    pins = set()
    for suffix in ("-spec", "-timed-spec"):
        report = load(suffix)
        assert report["engines"] == ["base", *MODES]
        assert all(sum(v.values()) == report["cases"] == 13841 for v in report["base"].values())
        pins.add(report["pin"])
        for d in report["differences"]:
            assert d["kind"] == "overflow" and d["case"] in oracle["results"]
        def changes(mode):
            return [{k: v for k, v in d.items() if k != "mode"}
                    for d in report["differences"] if d["mode"] == mode]
        assert all(changes(mode) == changes("off") for mode in MODES)
        print(suffix, report["cases"], "cases per style,", len(report["differences"]), "overflow changes")
    assert len(pins) == 1


def stop_control(load):
    report = load("-stop-spec")
    assert report["engines"] == ["base", "pair", "stop"]
    assert report["cases"] == 13841
    assert all(d["kind"] == "overflow" for d in report["differences"])
    assert [(d["case"], d["style"], d["new"]) for d in report["differences"] if d["mode"] == "pair"] == [
        (d["case"], d["style"], d["new"]) for d in report["differences"] if d["mode"] == "stop"]
    print("stop control", len(report["differences"]), "overflow changes")
    counters = load("-stop-counts")
    assert counters["inputs"] == 139
    for name, data in counters["cases"].items():
        assert data["expanded"] == data["compressed"]
        retry, stop = (data["expanded"][m] for m in ("pair", "stop"))
        if name in ("bulma", "contrast_mixed"):
            assert retry == stop
        if name == "contrast_miss":
            assert retry["contrast.fallback/0"] == 1024 and stop["contrast.fallback/0"] == 32
        if name == "contrast_recover":
            assert retry["contrast.fallback/0"] == stop["contrast.fallback/0"] == 32
            assert retry["contrast.then/0"] + retry["contrast.else/0"] == 992
            assert "contrast.then/0" not in stop and "contrast.else/0" not in stop
    expected = {(name, "retry") for name in counters["cases"]}
    expected.update((name, "previous") for name in ("contrast_miss", "contrast_recover"))
    return expected


def report(folder):
    def load(suffix):
        return json.loads((folder / f"contrast{suffix}.json").read_text())

    counts(load("-counts"), load("-matrix"))
    specs(load)
    main = {(name, mode) for name in FRAMEWORKS for mode in ("pair", "all")}
    main.update(("bulma", mode) for mode in MODES)
    main.update((name, mode) for name in WORK for mode in ("branch", "pair"))
    paired = {(name, "pair") for name in (*FRAMEWORKS[:2], *WORK)}
    paired.update([("bulma", "branch"), ("bulma", "all")])
    builds = set()
    for group, expected in (("", main), ("-control", {(n, "all") for n in FRAMEWORKS}), ("-paired", paired),
                            ("-stop", stop_control(load))):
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
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/contrast")
    report(parser.parse_args().folder)
