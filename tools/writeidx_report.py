"""Reconcile per-operation clones with phase totals and replay the paired runs."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
from statistics import median

from writeidx_bench import BIN, CASES, LONG, MODES, ROOT
from reads_report import read, timing
from writeidx_sequences import source, digest


def validate(folder):
    def load(key):
        return read(folder / f"writeidx-{key}.json")

    prior = ROOT / "results/callcost"
    maps = load("maps")
    old = read(prior / "callcost-maps.json")
    assert maps["version"] == old["version"] == "1.104.1"
    assert maps["errors"] == old["errors"] and maps["combinations"] == 72
    assert set(maps["sha256"]) == {"matrix.scss", "guards.scss", "weave.scss", "parse.scss",
                                  "aliases.scss", "grow.scss", "lookups.scss", "index_guards.scss"}
    for name, styles in maps["sha256"].items():
        if name in old["sha256"]:
            assert styles == old["sha256"][name]
        assert set(styles) == {"expanded", "compressed"}
        for row in styles.values():
            assert set(row) == {"css", "mappings"} and all(len(bytes.fromhex(h)) == 32 for h in row.values())

    for prefix in ("", "timed-"):
        spec = load(prefix + "spec")
        baseline = read(prior / f"callcost-{prefix}spec.json")
        assert spec["pin"] == baseline["pin"] and spec["cases"] == 13841
        assert spec["engines"] == ["base", *MODES] and spec["base"] == baseline["base"]
        assert load(prefix + "overflow") == read(prior / f"callcost-{prefix}overflow.json")
        moved = {221260: (725, 685), 221262: (553, 530), 221264: (752, 712), 221292: (552, 529)}
        assert spec["differences"] == ([] if prefix else [
            dict(mode="index", case=f"libsass-todo-issues/issue_{case}", style=style,
                 kind="overflow", old=[1, before], new=[1, after])
            for case, (before, after) in moved.items() for style in ("expanded", "compressed")])

    sequences = load("sequences")
    assert len(sequences) == 32
    for i, row in enumerate(sequences):
        assert row["source"] == digest(source(i).encode())
        assert set(row) == {"source", "expanded", "compressed"}
        assert all(len(bytes.fromhex(h)) == 32 for h in row.values())
    data = load("counts")
    old = read(prior / "callcost-counts.json")["cases"]
    probe = read(prior / "callcost-detach.json")["cases"]
    assert data["inputs"] == 193
    assert set(data["cases"]) == {k.removesuffix("-c") for k in CASES} | {"aliases", "lookups", "index_guards"}
    events = {"calls", "moved", "reuse", "indexed", "scanned", "overwrite"}
    for name, styles in data["cases"].items():
        assert set(styles) == {"expanded", "compressed"}
        for style, records in styles.items():
            assert tuple(records) == tuple(BIN)
            if name in old:
                for mode in ("cold", "reuse"):
                    assert records[mode] == old[name][style][mode]
            for mode, rec in records.items():
                ops = rec["operations"]
                combined = Counter()
                for row in ops.values():
                    combined.update({k: v for k, v in row.items() if k not in events})
                assert combined == rec["phases"].get("builtins", {})
                assert all(0 <= v <= rec["total"][k] for k, v in rec["builtins"].items())
                wrapper = ops.get("wrapper:map:set", {})
                reused = wrapper.get("reuse", 0)
                moved = wrapper.get("moved", 0)
                assert wrapper.get("calls", 0) == reused + moved + ops.get("map:set", {}).get("calls", 0)
                writes = wrapper.get("indexed", 0) + wrapper.get("scanned", 0)
                assert wrapper.get("overwrite", 0) <= writes <= reused
                if mode != "index":
                    assert writes == 0
                if name in probe and mode in ("reuse", "detach"):
                    assert dict(wrapper=wrapper, builtins=rec["phases"].get("builtins", {})) == probe[name][style][mode]
            cold, reuse, detach, index = records.values()
            assert index["phases"] == detach["phases"]
            if name in ("bootstrap", "fontawesome", "large"):
                assert cold == reuse == detach == index
            if name in ("bulma", "lookups", "aliases"):
                assert index == detach
            row = index["operations"].get("wrapper:map:set", {})
            sizes = {"grow128": 128, "grow": 512, "grow1024": 1024}
            if name in sizes:
                n = sizes[name]
                assert row == dict(calls=n, reuse=n-1, indexed=n-68, scanned=4)
                assert detach["total"]["bytes"] < index["total"]["bytes"] < cold["total"]["bytes"]
            if name == "replace_keys":
                assert row["overwrite"] == 512
            if name == "alternate":
                assert row.get("indexed", 0) == 0 and row["scanned"] == 384
            if name == "index_guards":
                assert row["indexed"] > 0 and row["overwrite"] > 0
    return data["cases"]


def report(folder):
    cases = validate(folder)
    runs = {}
    for kind, sizes in (("time", CASES), ("long", LONG)):
        _, n = timing(folder, kind, sizes, "writeidx", "cold", tuple(BIN)[1:], LONG)
        assert n == 8
        runs[kind] = {}
        for suffix in ("", "-confirm"):
            data = read(folder / f"writeidx-{kind}{suffix}.json")
            runs[kind][data["cpu"]] = data["cases"]
            for key, row in data["cases"].items():
                samples = row["samples"]
                for base, after in (("reuse", "detach"), ("detach", "index")):
                    ratios = [median(a[event] / b[event] for a, b in zip(samples[base], samples[after], strict=True))
                              for event in ("instructions", "cycles", "us")]
                    print(kind, data["cpu"], key, base, after, *(round(v, 4) for v in ratios))
    assert set(runs["time"]) == set(runs["long"])
    template = (ROOT / "writeidx/results.html").read_text()
    payload = json.dumps(dict(cases=cases, runs=runs), allow_nan=False)
    return template.replace("__RESULTS__", payload.replace("<", r"\u003c"))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/writeidx")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    html = report(args.folder)
    path = args.folder / "writeidx.html"
    if args.write:
        path.write_text(html)
    elif html != path.read_text():
        raise SystemExit(f"{path} differs from the captures")
