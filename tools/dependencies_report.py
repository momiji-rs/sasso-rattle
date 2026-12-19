"""Recalculate speedups and check dependency invalidations and retry behavior."""
from argparse import ArgumentParser
import json
from math import isclose
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
MODES = ("base", "watch", "backoff", "both")
WORK = ("deps_stable", "deps_periodic", "deps_churn")


def check_counts(data):
    assert data["errors"]["version"] == "1.104.1"
    expanded, compressed = data["errors"]["dart"]
    assert expanded == compressed and min(expanded[1:]) > 0
    for style in ("expanded", "compressed"):
        rows = {k: v[style] for k, v in data["cases"].items()}

        def total(name, mode, event):
            return sum(n for k, n in rows[name][mode].items() if k.startswith(event + "."))

        for name, modes in rows.items():
            assert list(modes) == list(MODES)
            for mode, counts in modes.items():
                for label, n in counts.items():
                    event, key = label.split(".", 1)
                    if event == "miss":
                        assert n == sum(counts.get(f"{e}.{key}", 0) for e in ("stored", "rejected", "other"))
                    if event in ("guarded", "stale"):
                        assert mode in ("watch", "both")
                    if event in ("bypass", "pause"):
                        assert mode in ("backoff", "both")
        for mode in MODES:
            assert rows["bulma"][mode]["hit.bulmaStringToNumber/1"] == 1653
            assert total("memo_rotate", mode, "hit") == 1003
            assert not rows["large"][mode] and not rows["fontawesome"][mode]
            assert total("bootstrap", mode, "rejected") == (22 if mode in ("backoff", "both") else 114)
            assert not total("bootstrap", mode, "hit")
            for name in (*WORK, "memo_changing"):
                assert sum(total(name, mode, e) for e in ("hit", "miss", "bypass")) == 1024
            for name in ("deps_churn", "memo_changing"):
                assert not total(name, mode, "hit")
            assert rows["deps_mixed"][mode]["hit.mixed/1"] == 8
            assert not total("memo_shadow", mode, "hit")
        for mode in ("watch", "both"):
            assert total("deps_stable", mode, "hit") == 1023
            assert total("deps_periodic", mode, "hit") == 1007
            assert total("deps_periodic", mode, "stale") == 16
            assert rows["deps_lexical"][mode]["hit.read/1"] == 3
            assert rows["deps_lexical"][mode]["stale.read/1"] == 1
            guard = rows["deps_guards"][mode]
            assert guard["hit.four/1"] == 1 and guard["rejected.five/1"] == 2
            assert guard["stale.choose/1"] == 3 and guard["hit.choose/1"] == 4
            assert guard["rejected.warn-if/1"] == 2 and guard["stale.warn-if/1"] == 1
            assert guard["stale.precise/1"] == 1 and guard["stale.length-of-label/1"] == 2
            assert guard["stale.flag/1"] == 2 and guard["rejected.flag/1"] == 2
        for mode in ("backoff", "both"):
            assert total("bootstrap", mode, "bypass") == 92
            assert total("deps_mixed", mode, "bypass") == 56
            for name in ("deps_churn", "memo_changing"):
                assert total(name, mode, "bypass") == 908
                assert total(name, mode, "pause") == 29
        assert total("deps_churn", "watch", "stale") == 1023
        assert total("deps_churn", "both", "stale") == 116
        assert total("deps_recover", "watch", "hit") == 116
        assert total("deps_recover", "both", "hit") == 91
        assert total("deps_recover", "both", "bypass") == 32
    print(data["inputs"], "CSS inputs per style and one late error")
    print("Combined policy, expanded")
    events = ("hit", "miss", "guarded", "stale", "pause", "bypass")
    print("Input          ", *(f"{e:>8}" for e in events))
    for name, styles in data["cases"].items():
        counts = styles["expanded"]["both"]
        print(f"{name:15}", *(f"{sum(n for k, n in counts.items() if k.startswith(e + '.')):8}" for e in events))


def report(folder):
    def load(suffix):
        return json.loads((folder / f"dependencies{suffix}.json").read_text())

    check_counts(load("-counts"))
    builds = set()
    for group in ("", "-control"):
        runs = []
        for suffix in ("", "-confirm"):
            data = load(group + suffix)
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
        if group:
            expected = {(n, v) for n in ("memo_changing", "deps_churn") for v in ("backoff", "both")}
        else:
            main = ("bootstrap", "bulma", "fontawesome", "large", "memo_changing", "memo_rotate", *WORK)
            expected = {(n, v) for n in main for v in MODES[1:]}
            expected.update((n, "base") for n in ("bootstrap", "bulma", "memo_changing", "deps_churn"))
        assert set(first) == expected and list(first) == list(reversed(second))
        print("Reference", "experiment 29" if group else "experiment 30")
        print("Input           Variant     Wall ratio          User instructions")
        for name, mode in first:
            a, x = first[name, mode]
            b, y = second[name, mode]
            print(f"{name:15} {mode:10} {a:6.3f} / {b:6.3f}    {x:+7.3f}% / {y:+7.3f}%")
    assert len(builds) == 1
    overflow = load("-overflow")
    assert overflow["version"] == "1.104.1"
    for suffix in ("-spec", "-timed-spec"):
        spec = load(suffix)
        assert spec["engines"] == ["base", "control", *MODES[1:]]
        assert all(sum(v.values()) == spec["cases"] for v in spec["base"].values())
        if suffix == "-timed-spec":
            assert not spec["differences"]
        for d in spec["differences"]:
            assert d["kind"] == "overflow" and d["case"] in overflow["results"]

        def changes(mode):
            return [{k: v for k, v in d.items() if k != "mode"}
                    for d in spec["differences"] if d["mode"] == mode]

        assert all(changes(mode) == changes("control") for mode in MODES[1:])
        print(suffix, spec["cases"], "cases per style,", len(spec["differences"]), "overflow location changes")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/dependencies")
    report(parser.parse_args().folder)
