"""Compare SCSS parse results, parse/drop latency and live tree RSS on Linux."""
import json
from statistics import median
import subprocess as sp

from run import BUILD, ROOT, arguments, benchmark, invoke

RUST = BUILD / "parse-rust"
ARENA = BUILD / "parse-arena"
RATTLE = ROOT / "bazel-bin/parsebench/parsebench"
PROVED = RATTLE.with_name("parsebench_proved")
INPUTS = BUILD / "parser-inputs"
# Additional trees per process. Target tens of MiB of RSS per fixture.
WORKLOADS = {
    "handwritten/main": 2048,
    "generated/large": 256,
    "gate/each_map": 2048,
    "gate/extend_heavy": 320,
    "gate/large_map_literal": 128,
    "gate/legacy_deprecations": 4096,
    "gate/module_calls": 3072,
    "gate/selector_lists": 256,
    "gate/user_functions": 2048,
}


def check():
    files = []
    for folder, count in (("corpus", 195), ("diagnostics", 77)):
        paths = sorted((INPUTS / folder).rglob("*.scss"))
        if len(paths) != count:
            raise SystemExit(f"Unexpected {folder} count: {len(paths)}")
        files.extend(paths)
    # Test error spans across byte offsets, line boundaries and Unicode scalars.
    edge = INPUTS / "edge.scss"
    errors = 0
    endings = ["color: (", "$x: 1 +", "a: 'open", "@if (", "content: #{", "/* open"]
    for i, path in enumerate(files):
        source = path.read_bytes()
        ending = endings[i % len(endings)]
        for suffix in (b"", ("\r\n.紅葉🔥 {\n  " + ending).encode()):
            if suffix:
                edge.write_bytes(source + suffix)
            test = edge if suffix else path
            expected, _ = invoke(RUST, "check", test, 0)
            if not expected.startswith(b"Err(Error {" if suffix else b"Ok(Stylesheet {"):
                raise SystemExit(f"Unexpected result on {path.name}, suffix={bool(suffix)}")
            errors += bool(suffix)
            for binary in (ARENA, RATTLE, PROVED):
                actual, _ = invoke(binary, "check", test, 0)
                if actual != expected:
                    i = next((i for i, (a, b) in enumerate(zip(expected, actual)) if a != b),
                             min(len(expected), len(actual)))
                    raise SystemExit(f"{binary.name} mismatch on {path}, suffix={bool(suffix)}, "
                                     f"byte {i}: {expected[i:i+80]!r} vs {actual[i:i+80]!r}")
    print(f"Rust arena and both Rattle builds matched {len(files)} AST dumps and {errors} parser errors.")


def cases():
    for variant, rust, binary in (("base", RUST, RATTLE), ("cursor", RUST, PROVED),
                                  ("arena", ARENA, RATTLE)):
        for name in WORKLOADS:
            path = INPUTS / "corpus" / (name + ".scss")
            yield variant, path.stem, path, (rust, "parse"), (binary, "parse")


def memory():
    rows = []
    print("Incremental resident KiB per additional live tree (median of 3 processes)")
    for name, count in WORKLOADS.items():
        path = INPUTS / "corpus" / (name + ".scss")
        row = {"input": name, "bytes": path.stat().st_size, "additional_trees": count}
        values = []
        for label, binary in (("rust", RUST), ("rattle", RATTLE), ("cursor", PROVED)):
            pairs = []
            for _ in range(3):
                before, after = map(int, sp.check_output([binary, "memory", path, str(count)]).split())
                if not 0 < before < after:
                    raise SystemExit(f"Unexpected RSS on {name} for {label}")
                pairs.append([before, after])
            row[label + "_rss_kib"] = pairs
            values.append(median((b - a) / count for a, b in pairs))
        print(f"{name:28} Rust {values[0]:7.2f}  Rattle {values[1]:7.2f}  cursor {values[2]:7.2f}")
        rows.append(row)
    return rows


if __name__ == "__main__":
    args = arguments()
    check()
    if args.bench:
        benchmark(args.cpu, args.rounds, cases(), "parser.json")
        path = BUILD / "parser.json"
        results = json.loads(path.read_text())
        results["memory"] = memory()
        path.write_text(json.dumps(results, indent=2) + "\n")
