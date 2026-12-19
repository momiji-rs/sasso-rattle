"""Recompute full-compile results and check that each omitted item is accounted for."""
from argparse import ArgumentParser
import json
from pathlib import Path
from statistics import median

from shades_report import pair
from tailguard_bench import CASES, FRAMEWORKS, MODES, cases, matrix

ROOT = Path(__file__).resolve().parents[1]


def counters(data):
    assert data["inputs"] == 157 and data["combinations"] == matrix()[1] == 200
    assert data["errors"]["version"] == "1.104.1"
    a, b = data["errors"]["dart"]
    assert a == b and min(a[1:]) > 0
    assert set(data["cases"]) == set(CASES)
    print("Input           before  after  later  direct  skipped")
    for name, styles in data["cases"].items():
        modes = styles["expanded"]
        assert set(modes) == set(MODES) and modes == styles["compressed"]
        off = modes["off"]
        for mode, row in modes.items():
            def hits(event):
                return row.get(f"tail.{event}/0", 0)

            # Both a false guard and a direct branch bypass exec([If]).
            # The branch body still runs in a normal scope.
            skipped = hits("skipped")
            removed = skipped + hits("direct")
            assert row["whole.scope/0"] == off["whole.scope/0"]
            assert off["whole.exec/0"] - row["whole.exec/0"] == removed, (name, mode)
            assert hits("before") + hits("after") + hits("late") <= hits("candidate")
            if mode != "stream":
                assert not hits("direct") and not hits("late")
            else:
                assert hits("direct") == hits("taken")
                print(f"{name:16}", *(f"{hits(e):6}" for e in ("before", "after", "late", "direct", "skipped")))
            if (name in FRAMEWORKS and name != "bulma") or name == "tail_alias":
                assert row == off
            if name == "bulma":
                assert off["whole.expr/0"] - row["whole.expr/0"] == 2 * removed
                assert skipped == dict(off=0, before=7560, after=8820, both=9180, stream=9180)[mode]
                if mode == "stream":
                    assert (hits("candidate"), hits("before"), hits("after"), hits("direct")) == (441, 360, 81, 81)
            if mode != "stream":
                continue
            if name == "tail_late":
                assert hits("late") == 64 and skipped == 64 * 29
            if name in ("tail_short", "tail_active"):
                assert not skipped and hits("direct") == 2048
            if name in ("tail_insert", "tail_empty"):
                assert hits("after") == 64 and skipped == 64 * 31
            if name == "tail_guards":
                assert hits("reject") == 2
            if name == "tail_matrix":
                assert hits("candidate") == 200 and hits("late") > 0


def report(folder):
    def load(key):
        return json.loads((folder / f"tailguard-{key}.json").read_text())

    counters(load("counts"))
    pins = set()
    for label in ("spec", "timed-spec"):
        spec = load(label)
        pins.add(spec["pin"])
        assert spec["engines"] == ["base", *MODES] and not spec["differences"]
        assert set(spec["base"]) == {"expanded", "compressed"}
        assert all(sum(row.values()) == spec["cases"] == 13841 for row in spec["base"].values())
    assert len(pins) == 1
    builds = set()
    control = load("control")
    builds.add((control["pin"], control["rustc"]))
    assert control["bulma"] == "1.0.4" and control["iterations"] == 4
    assert set(control["sha256"]) == {"expanded", "compressed"}
    counts = control["instructions"]
    for name in ("original", "unrolled"):
        for mode in ("off", "stream"):
            samples = counts[name][mode]
            assert len(samples) == control["rounds"] and min(samples) > 0
            print(name, mode, round(median(samples)))
    base = median(counts["original"]["off"])
    scan = median(counts["original"]["stream"])
    edited = median(counts["unrolled"]["off"])
    print(f"Instruction reduction vs source edit: {100 * (base - scan) / (base - edited):.2f}%")
    for group in ("previous", "paired", "stock"):
        runs = [load(group + suffix) for suffix in ("", "-confirm")]
        builds.update((r["sasso"], r["rustc"]) for r in runs)
        first, second = map(pair, runs)
        assert list(first) == [(name, mode) for mode, name, *_ in cases(group)] == list(reversed(second))
        cpus = [r["cpu"] for r in runs]
        assert len(set(cpus)) == 2
        print(group, "wall ratio and instruction change on CPUs", *cpus)
        for name, mode in first:
            a, x = first[name, mode]
            b, y = second[name, mode]
            print(f"{name:16} {mode:10} {a:6.3f} / {b:6.3f}   {x:+7.3f}% / {y:+7.3f}%")
    for suffix in ("", "-confirm"):
        data = load("cycles" + suffix)
        builds.add((data["pin"], data["rustc"]))
        assert data["iterations"] == 12
        a, b = (data["bulma"][k] for k in ("off", "stream"))
        assert len(a) == len(b) == 2 * data["rounds"]
        for metric in ("us", "cycles", "instructions"):
            ratios = [old[metric] / new[metric] for old, new in zip(a, b, strict=True)]
            ratio = median(r[metric] for r in a) / median(r[metric] for r in b)
            print(data["cpu"], metric, f"{ratio:.3f}x, {100 / ratio - 100:+.3f}%,",
                  f"paired median {median(ratios):.3f}x, {sum(r > 1 for r in ratios)}/{len(a)} wins")
    assert len(builds) == 1


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/tailguard")
    report(parser.parse_args().folder)
