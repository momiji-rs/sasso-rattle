"""Check color cache dependencies, timing captures and ordinary and timed diagnostics."""
from argparse import ArgumentParser
import json
from pathlib import Path

from reads_report import read, timing
from adaptive_bench import BIN, CASES, LONG, MODES, ROOT
from adaptive_matrix import sources, digest, WIDTHS


def validate(folder):
    def load(key):
        return read(folder / f"adaptive-{key}.json")

    prior = ROOT / "results/chroma"
    for prefix in ("", "timed-"):
        spec = load(prefix + "spec")
        old = read(prior / f"chroma-{prefix}spec.json")
        assert spec["pin"] == old["pin"] and spec["cases"] == 13841
        assert spec["engines"] == ["base", *MODES] and spec["base"] == old["base"]
        assert load(prefix + "overflow") == read(prior / f"chroma-{prefix}overflow.json")
        columns = {"libsass-todo-issues/issue_221260": (685, 676),
                   "libsass-todo-issues/issue_221264": (712, 703)}
        expected = set() if prefix else {(key, mode, style) for key in columns for mode in ("recent",)
                                         for style in ("expanded", "compressed")}
        assert len(spec["differences"]) == len(expected)
        for change in spec["differences"]:
            expected.remove((change["case"], change["mode"], change["style"]))
            assert change["kind"] == "overflow"
            assert change["old"][0] == change["new"][0] == 1
            assert (change["old"][1], change["new"][1]) == columns[change["case"]]
    maps = load("maps")
    old = read(prior / "chroma-maps.json")
    assert maps["version"] == old["version"] == "1.104.1"
    assert maps["errors"] == old["errors"] and maps["combinations"] == 72
    assert set(maps["sha256"]) == {"matrix.scss", "guards.scss", "weave.scss", "parse.scss",
                                  "brightness.scss", "promotion.scss"}
    for name, styles in maps["sha256"].items():
        if name in old["sha256"]:
            assert styles == old["sha256"][name]
        assert set(styles) == {"expanded", "compressed"}
        for row in styles.values():
            assert set(row) == {"css", "mappings"} and all(len(bytes.fromhex(h)) == 32 for h in row.values())

    def total(row, key):
        return sum(row.get(key, {}).values())

    def check_hits(row):
        assert total(row, "hits") == total(row, "table") + total(row, "window")
        assert total(row, "stored") <= total(row, "miss")
        assert total(row, "distant") <= total(row, "grow")

    matrix = load("matrix")
    assert set(matrix) == set(dict(sources()))
    prior_matrix = read(prior / "chroma-matrix.json")
    cycles = {}
    for name, source in sources():
        row = matrix[name]
        assert row["source"] == digest(source.encode())
        for style in ("expanded", "compressed"):
            assert len(bytes.fromhex(row[style]["css"])) == 32
            counts = row[style]["counts"]
            assert tuple(counts) == tuple(BIN)
            if name in prior_matrix:
                prev = prior_matrix[name][style]
                assert prev["css"] == row[style]["css"] and prev["counts"] == counts["pairs"]
            for mode in MODES:
                r = counts[mode]
                check_hits(r)
                if name in ("table", "helper"):
                    assert r["stale"] == {"contrast-ratio": 1, "luminance": 1}
                if name in ("shadow", "repeated"):
                    assert row[style]["warnings"] == 2
                if name == "user_module":
                    assert row[style]["warnings"] == 2
                    assert r["skip"] == {"label": 2} and "hits" not in r
                if name == "default":
                    assert "hits" not in r
                if name == "guard_change":
                    assert r["stale"] == r["grow"] == {"component": 1}
                    assert r["hits"] == {"component": 3}
                if name == "burst":
                    assert total(r, "full") == 2 and total(r, "stored") == 256
                if name in ("conditional", "returns"):
                    expected_hits = 4 if name == "returns" else 2
                    assert total(r, "hits") == (expected_hits if mode == "more" else 0)
            if name.startswith("cycle_"):
                width = int(name.split("_")[1])
                assert width in WIDTHS
                hits = {k: total(r, "hits") for k, r in counts.items()}
                recent = 3 * width if width <= 4 else 0
                history = 2 * width + 4 if 4 < width <= 68 else recent
                assert hits == dict(loops=0, pairs=3 * width, recent=recent, history=history, more=history)
                assert cycles.setdefault(width, hits) == hits
    assert tuple(cycles) == WIDTHS

    counts = load("counts")
    assert counts["inputs"] == 216
    assert set(counts["cases"]) == {k.removesuffix("-c") for k in CASES}
    before = read(prior / "chroma-counts.json")["cases"]
    for name, styles in counts["cases"].items():
        assert set(styles) == {"expanded", "compressed"}
        for style, records in styles.items():
            assert tuple(records) == tuple(BIN)
            loops, pairs, recent, history, more = records.values()
            if name in before:
                for mode in ("loops", "pairs"):
                    assert records[mode] == before[name][style][mode]
            for mode in MODES:
                r = records[mode]
                check_hits(r)
                assert 0 < r["calls"]["owned"] <= loops["calls"]["owned"]
                if name == "bootstrap":
                    assert r["hits"] == pairs["hits"] and r["calls"] == pairs["calls"]
                    assert r["helper"] == {"divide": 2} and total(r, "grow") == 2
                if name == "distinct":
                    assert total(r, "evict") == 252 and "grow" not in r and "hits" not in r
                if name == "palette":
                    assert total(r, "window") == 510 and "grow" not in r
                if name == "spacing":
                    assert total(r, "hits") == (0 if mode == "recent" else 228)
                if name in ("brightness", "opaque", "bulma"):
                    expected = 53 if name == "bulma" else 510
                    assert total(r, "hits") == (expected if mode == "more" else 0)
    return counts["cases"], cycles


def report(folder):
    cases, cycles = validate(folder)
    traffic = read(folder / "adaptive-traffic.json")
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
        _, n = timing(folder, kind, sizes, "adaptive", "pairs", ("loops", *MODES), LONG)
        assert n == 8
        runs[kind] = {}
        for suffix in ("", "-confirm"):
            data = read(folder / f"adaptive-{kind}{suffix}.json")
            runs[kind][data["cpu"]] = data["cases"]
    assert set(runs["time"]) == set(runs["long"])
    template = (ROOT / "adaptive/results.html").read_text()
    payload = json.dumps(dict(cases=cases, runs=runs, cycles=cycles), allow_nan=False)
    return template.replace("__RESULTS__", payload.replace("<", r"\u003c"))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT / "results/adaptive")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    html = report(args.folder)
    path = args.folder / "adaptive.html"
    if args.write:
        path.write_text(html)
    elif html != path.read_text():
        raise SystemExit(f"{path} differs from the captures")
