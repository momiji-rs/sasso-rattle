"""Check color cache dependencies, timing captures and ordinary and timed diagnostics."""
from argparse import ArgumentParser
import json
from pathlib import Path

from reads_report import read, timing
from chroma_bench import BIN, CASES, LONG, MODES, ROOT
from chroma_matrix import sources, digest


def validate(folder):
    def load(key):
        return read(folder / f"chroma-{key}.json")

    prior = ROOT / "results/units"
    for prefix in ("", "timed-"):
        spec = load(prefix + "spec")
        old = read(prior / f"units-{prefix}spec.json")
        assert spec["pin"] == old["pin"] and spec["cases"] == 13841
        assert spec["engines"] == ["base", *MODES] and spec["base"] == old["base"]
        assert load(prefix + "overflow") == read(prior / f"units-{prefix}overflow.json")
        columns = {"libsass-todo-issues/issue_221260": (676, 685),
                   "libsass-todo-issues/issue_221264": (703, 712)}
        expected = set() if prefix else {(key, mode, style) for key in columns for mode in MODES
                                         for style in ("expanded", "compressed")}
        assert len(spec["differences"]) == len(expected)
        for change in spec["differences"]:
            expected.remove((change["case"], change["mode"], change["style"]))
            assert change["kind"] == "overflow"
            assert change["old"][0] == change["new"][0] == 1
            assert (change["old"][1], change["new"][1]) == columns[change["case"]]
    maps = load("maps")
    old = read(prior / "units-maps.json")
    assert maps["version"] == old["version"] == "1.104.1"
    assert maps["errors"] == old["errors"] and maps["combinations"] == 72
    assert set(maps["sha256"]) == {"matrix.scss", "guards.scss", "weave.scss", "parse.scss",
                                  "rebind_color.scss", "color_effects.scss"}
    for name, styles in maps["sha256"].items():
        if name in old["sha256"]:
            assert styles == old["sha256"][name]
        assert set(styles) == {"expanded", "compressed"}
        for row in styles.values():
            assert set(row) == {"css", "mappings"} and all(len(bytes.fromhex(h)) == 32 for h in row.values())

    matrix = load("matrix")
    assert set(matrix) == set(dict(sources()))
    for name, source in sources():
        row = matrix[name]
        assert row["source"] == digest(source.encode())
        for style in ("expanded", "compressed"):
            assert len(bytes.fromhex(row[style]["css"])) == 32
            counts = row[style]["counts"]
            if name in ("table", "helper"):
                assert counts["stale"] == {"contrast-ratio": 1, "luminance": 1}
                assert counts["hits"] == {"contrast-ratio": 2, "luminance": 2}
                if name == "table":
                    assert counts["list"] == {"luminance": 2}
                else:
                    assert counts["helper"] == {"divide": 2}
            if name in ("shadow", "repeated"):
                assert row[style]["warnings"] == 2
            if name == "shadow":
                assert counts["shadow"] == {"lookup": 1} and counts["skip"]["red"] == 2
            if name == "repeated":
                assert counts["hits"]["seen"] == 1 and counts["skip"]["touch"] == 2
            if name == "capacity":
                assert counts["stored"]["component"] == 256
                assert counts["hits"] == counts["full"] == {"component": 2}
            if name == "default":
                assert counts["skip"]["f"] == 2 and "hits" not in counts
            if name == "exact":
                assert counts["hits"]["component"] == 2 and counts["miss"]["component"] == 5
            if name == "order":
                assert counts["hits"] == counts["miss"] == {"delta": 2}

    counts = load("counts")
    assert counts["inputs"] == 212
    assert set(counts["cases"]) == {k.removesuffix("-c") for k in CASES}
    before = read(prior / "units-counts.json")["cases"]
    for name, styles in counts["cases"].items():
        assert set(styles) == {"expanded", "compressed"}
        for style, records in styles.items():
            assert tuple(records) == tuple(BIN)
            loops, fixed, single, pairs = records.values()
            if name in before:
                assert loops["calls"] == before[name][style]["loops"]["calls"]
            for row in records.values():
                assert 0 < row["calls"]["owned"] <= loops["calls"]["owned"]
                for fn, stored in row.get("stored", {}).items():
                    assert stored <= row["miss"][fn]
                assert set(row.get("hits", {})) <= set(row.get("stored", {}))
            if name == "bootstrap":
                assert fixed["helper"] == {"divide": 296} and "hits" not in fixed
                assert single["helper"] == {"divide": 1} and pairs["helper"] == {"divide": 2}
                assert single["hits"] == {"luminance": 238}
                assert pairs["hits"] == {"contrast-ratio": 55, "luminance": 128}
                assert pairs["hits"]["contrast-ratio"] * 2 + pairs["hits"]["luminance"] == 238
                assert pairs["stored"] == {"luminance": 60, "contrast-ratio": 94}
                assert [r["calls"]["owned"] for r in records.values()] == [113329, 113329, 98811, 97711]
            if name == "bulma":
                assert all("hits" not in r and "miss" not in r for r in records.values())
            if name == "palette":
                assert single["hits"] == {"luminance": 1020} and pairs["hits"] == {"contrast-ratio": 510}
            if name == "distinct":
                assert all("hits" not in r and r["stored"] == {"luminance": 256}
                           for r in (fixed, single, pairs))
            if name == "rebind_color":
                assert pairs["list"] == {"channel-value": 2} and pairs["helper"] == {"channel-value": 1}
    return counts["cases"]


def report(folder):
    cases = validate(folder)
    traffic = read(folder / "chroma-traffic.json")
    assert set(traffic) == set(cases)
    for name, styles in cases.items():
        assert set(traffic[name]) == set(styles)
        for style, records in styles.items():
            measured = traffic[name][style]
            assert tuple(measured) == tuple(BIN)
            for label, row in measured.items():
                assert row["calls"]["compile"] == row["calls"]["emit"] == 1
                assert set(row["total"]) == {"alloc", "bytes", "copy_bytes", "realloc"}
                assert row["total"]["bytes"] > row["total"]["alloc"] > 0
                records[label]["total"] = row["total"]
    runs = {}
    for kind, sizes in (("time", CASES), ("long", LONG)):
        _, n = timing(folder, kind, sizes, "chroma", "loops", tuple(BIN)[1:], LONG)
        assert n == 8
        runs[kind] = {}
        for suffix in ("", "-confirm"):
            data = read(folder / f"chroma-{kind}{suffix}.json")
            runs[kind][data["cpu"]] = data["cases"]
    assert set(runs["time"]) == set(runs["long"])
    template = (ROOT / "chroma/results.html").read_text()
    payload = json.dumps(dict(cases=cases, runs=runs), allow_nan=False)
    return template.replace("__RESULTS__", payload.replace("<", r"\u003c"))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/chroma")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    html = report(args.folder)
    path = args.folder / "chroma.html"
    if args.write:
        path.write_text(html)
    elif html != path.read_text():
        raise SystemExit(f"{path} differs from the captures")
