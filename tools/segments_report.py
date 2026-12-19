"""Verify selector clone histograms and compute changes against experiment 37."""
from argparse import ArgumentParser
import json
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
MODES = ("owned", "atoms", "parts", "both", "thin")
CASES = ("bootstrap", "bulma", "extend_heavy", "weave", "parse", "fontawesome", "large")


def count(row, label):
    return sum(n for k, n in row["hist"].items() if k.startswith(label + "/"))


def delta(before, after):
    return 100 * (after / before - 1) if before else 0


def counts(data):
    assert data["inputs"] == 160
    assert set(data["cases"]) == {*CASES, "segment_guards"}
    for name, styles in data["cases"].items():
        assert set(styles) == {"expanded", "compressed"}
        for layouts in styles.values():
            assert tuple(layouts) == MODES
            base = layouts["owned"]
            assert base["hist"] == layouts["atoms"]["hist"]
            assert layouts["parts"]["hist"] == layouts["both"]["hist"] == layouts["thin"]["hist"]
            for row in layouts.values():
                assert row["calls"] == base["calls"]
                for kind in ("Atoms", "Parts"):
                    for event in ("new", "clone", "unread"):
                        total = count(row, kind + "." + event)
                        if event == "unread":
                            assert total <= count(row, kind + ".clone")
                        if kind == "Parts" or event == "new":
                            assert total == count(base, kind + "." + event)
                for field in row["extend"]:
                    assert 0 <= row["extend"][field] <= row["total"][field]
        for key, row in styles["expanded"].items():
            assert row["hist"] == styles["compressed"][key]["hist"]
        base, thin = (styles["expanded"][k] for k in ("owned", "thin"))
        if name == "parse":
            assert count(base, "Atoms.clone") == count(base, "Parts.clone") == 0
        if name == "large":
            assert not base["hist"] and base["total"] == thin["total"]
        print(name, "built / cloned / discarded unread")
        for kind in ("Atoms", "Parts"):
            print(kind, [[count(r, kind + "." + e) for e in ("new", "clone", "unread")] for r in (base, thin)])
        for part in ("total", "extend"):
            print(part, *(f"{field} {base[part][field]} -> {thin[part][field]} "
                          f"({delta(base[part][field], thin[part][field]):+.2f}%)" for field in ("alloc", "bytes")))


def report(folder):
    def load(key):
        return json.loads((folder / f"segments-{key}.json").read_text())

    counts(load("counts"))
    maps = load("maps")
    assert maps["version"] == "1.104.1" and maps["combinations"] == 72
    assert maps["errors"][0] == maps["errors"][1]
    assert set(maps["sha256"]) == {"matrix.scss", "weave.scss", "guards.scss", "parse.scss"}
    for styles in maps["sha256"].values():
        assert set(styles) == {"expanded", "compressed"}
        for hashes in styles.values():
            assert set(hashes) == {"css", "mappings"} and all(len(bytes.fromhex(h)) == 32 for h in hashes.values())
    spec = load("spec")
    assert spec == load("timed-spec") and not spec["differences"]
    assert spec["engines"] == ["base", *MODES[1:]]
    assert set(spec["base"]) == {"expanded", "compressed"}
    assert all(sum(row.values()) == spec["cases"] == 13841 for row in spec["base"].values())
    memory = load("memory")
    assert set(memory["peak_kib"]) == set(CASES)
    for name, modes in memory["peak_kib"].items():
        assert tuple(modes) == MODES
        assert all(len(x) == memory["rounds"] and min(x) > 0 for x in modes.values())
        print(name, "peak MiB", *(f"{median(x)/1024:.2f}" for x in modes.values()))

    builds = set()
    for group in ("time", "pairs", "stock"):
        runs = [load(group + suffix) for suffix in ("", "-confirm")]
        builds.update((r["pin"], r["rustc"]) for r in runs)
        assert runs[0]["cpu"] != runs[1]["cpu"]
        reference = "stock" if group == "stock" else "owned"
        modes = MODES if group == "time" else (reference, "thin")
        expected = (*CASES, "bootstrap-c", "bulma-c") if group == "time" else CASES[:3]
        for run in runs:
            assert set(run["cases"]) == set(expected)
            for row in run["cases"].values():
                assert tuple(row["samples"]) == modes and row["iterations"] >= 2
                for samples in row["samples"].values():
                    assert len(samples) == 2 * run["rounds"]
                    assert all(set(s) == {"us", "cycles", "instructions"} and min(s.values()) > 0 for s in samples)

        def strip_style(r):
            return [k for k in r["cases"] if not k.endswith("-c")]

        assert strip_style(runs[0]) == strip_style(runs[1])[::-1]
        print(group, "CPUs", *(r["cpu"] for r in runs))
        for name in expected:
            for layout in modes[1:]:
                results = []
                for r in runs:
                    records = r["cases"][name]["samples"]
                    a, b = records[reference], records[layout]
                    values = []
                    for key in ("us", "cycles", "instructions"):
                        before = median(x[key] for x in a)
                        after = median(x[key] for x in b)
                        ratios = [x[key]/y[key] for x, y in zip(a, b, strict=True)]
                        if group == "time":
                            values.append(f"{before/after:.3f}x" if key == "us" else f"{delta(before, after):+.3f}%")
                        else:
                            values.append(f"{median(ratios):.3f}x ({sum(v>1 for v in ratios)}/{len(a)})")
                    results.append(" ".join(values))
                print(f"{name:14} {layout:5}", " | ".join(results))
    assert len(builds) == 1


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/segments")
    report(parser.parse_args().folder)
