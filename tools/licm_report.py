"""Recalculate full-compile speedups and verify checked loop reuse."""
from argparse import ArgumentParser
import json
from math import isclose
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
MODES = ("off", "first", "prefix")
FRAMEWORKS = ("bootstrap", "bulma", "fontawesome", "large")
WORK = ("licm_long", "licm_short", "licm_late", "licm_early")


def check_counts(data):
    assert data["errors"]["version"] == "1.104.1"
    expanded, compressed = data["errors"]["dart"]
    assert expanded == compressed and min(expanded[1:]) > 0
    for style in ("expanded", "compressed"):
        for name, (captures, hits, invalid, length) in {
            "bootstrap": (232, 1090, 0, 6),
            "licm_guards": (1, 2, 1, 5),
            "licm_long": (1, 1023, 0, 6),
            "licm_short": (512, 512, 0, 6),
            "licm_late": (1, 767, 1, 6),
            "licm_early": (1, 0, 1, 6),
            **{k: (0, 0, 0, 0) for k in (*FRAMEWORKS[1:], "licm_shadow")},
        }.items():
            row = data["cases"][name][style]
            assert set(row) == set(MODES)
            for mode, size in zip(MODES, (0, 1, length), strict=True):
                expected = {f"loop.{k}/{size}": n for k, n in
                            [("capture", captures), ("replay", hits), ("invalid", invalid)] if n and size}
                assert {k: n for k, n in row[mode].items() if k.startswith("loop.")} == expected
                if not hits:
                    assert row[mode]["expr.all/0"] == row["off"]["expr.all/0"]
        for mode in MODES:
            row = data["cases"]["bootstrap"][style][mode]
            print(style, mode, "Bootstrap visits, if, map-get", row["expr.all/0"],
                  row["expr.if/0"], row["expr.map-get/0"])
    print(data["inputs"], "CSS inputs per style and one late error")


def report(folder):
    def load(suffix):
        return json.loads((folder / f"licm{suffix}.json").read_text())

    check_counts(load("-counts"))
    builds = set()
    for group in ("", "-control", "-paired"):
        runs = []
        cpus = []
        for suffix in ("", "-confirm"):
            data = load(group + suffix)
            cpus.append(data["cpu"])
            builds.add((data["sasso"], data["rustc"], data["model"]))
            results = {}
            for r in data["measurements"]:
                key = r["case"], r["variant"]
                assert key not in results
                assert len(r["stock_us"]) == len(r["candidate_us"]) == 2 * data["rounds"] > 0
                ratio = median(r["stock_us"]) / median(r["candidate_us"])
                assert isclose(ratio, r["speedup"])
                old, new = r["instructions"]
                assert min(old, new) > 0
                results[key] = ratio, 100 * (new / old - 1)
            runs.append(results)
        first, second = runs
        if group == "-control":
            expected = {(n, "prefix") for n in FRAMEWORKS}
        elif group == "-paired":
            expected = {(n, "prefix") for n in (*FRAMEWORKS[:2], *WORK)}
        else:
            expected = {(n, v) for n in (*FRAMEWORKS, *WORK) for v in MODES[1:]}
            expected.update((n, "off") for n in ("bootstrap", "bulma", "licm_early"))
        assert set(first) == expected and list(first) == list(reversed(second))
        print("Reference", {"": "experiment 30", "-control": "stock", "-paired": "same binary off"}[group],
              "CPUs", *cpus)
        print("Input           Variant     Wall ratio          User instructions")
        for name, mode in first:
            a, x = first[name, mode]
            b, y = second[name, mode]
            print(f"{name:15} {mode:10} {a:6.3f} / {b:6.3f}    {x:+7.3f}% / {y:+7.3f}%")
    assert len(builds) == 1
    for suffix in ("", "-confirm"):
        batch = load("-cycles" + suffix)
        assert (batch["pin"], batch["rustc"]) == next(iter(builds))[:2]
        assert batch["iterations"] == 2
        print("CPU", batch["cpu"], "prefix relative to each reference, wall / cycles / instructions")
        for name, runs in batch["cases"].items():
            assert set(runs) == {"previous", *MODES}
            assert all(len(values) == 2 * batch["rounds"] > 0 for values in runs.values())
            for mode in ("previous", "off", "first"):
                changes = []
                for field in ("us", "cycles", "instructions"):
                    base = median(v[field] for v in runs[mode])
                    new = median(v[field] for v in runs["prefix"])
                    changes.append(f"{100 * (new / base - 1):+.2f}%")
                print(name, mode, *changes)
    overflow = load("-overflow")
    assert overflow["version"] == "1.104.1"
    for suffix in ("-spec", "-timed-spec"):
        spec = load(suffix)
        assert spec["engines"] == ["base", *MODES]
        assert all(sum(v.values()) == spec["cases"] for v in spec["base"].values())
        for d in spec["differences"]:
            assert d["kind"] == "overflow" and d["case"] in overflow["results"]

        def changes(mode):
            return [{k: v for k, v in d.items() if k != "mode"}
                    for d in spec["differences"] if d["mode"] == mode]

        assert all(changes(mode) == changes("off") for mode in MODES[1:])
        print(suffix, spec["cases"], "cases per style,", len(spec["differences"]), "overflow location changes")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/licm")
    report(parser.parse_args().folder)
