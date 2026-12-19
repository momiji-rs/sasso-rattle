"""Compare evaluation of warm SCSS trees and full in-memory compilation."""
import hashlib
import json
import os
import subprocess as sp

from run import BUILD, ROOT, arguments, benchmark, invoke, records

RUST = BUILD / "eval-rust"
ARENA = BUILD / "eval-arena"
PORT = BUILD / "eval-port"
RATTLE = ROOT / "bazel-bin/evalbench/evalbench"
CORPUS = BUILD / "eval-inputs"
CASES = sorted((ROOT / "evalbench/cases").glob("*.scss"))
FILES = CASES + [CORPUS / "generated/large.scss"] + sorted((CORPUS / "gate").glob("*.scss"))


def output(binary, mode, path):
    result, = records(invoke(binary, mode, path, 0)[0])
    if not result:
        raise SystemExit(f"Empty output from {binary.name} on {path.name}")
    return result


def check():
    if len(CASES) != 3 or len(FILES) != 11:
        raise SystemExit("Unexpected evaluator input count. Run make evaluator.")
    dart = None
    if os.getenv("DART_PARITY") == "1":
        dart = json.loads(sp.check_output(["node", ROOT / "tools/eval_oracle.cjs", *FILES]))
    manifest = json.loads((ROOT / "results/eval/dart-sass-1.104.1.json").read_text())
    total = 0
    for i, path in enumerate(FILES):
        for j, suffix in enumerate(("", "-c")):
            expected = output(RUST, "compile" + suffix, path)
            style = ("expanded", "compressed")[j]
            if hashlib.sha256(expected).hexdigest() != manifest[path.name][style]:
                raise SystemExit(f"Rust differs from the saved Dart Sass digest on {path.name} ({style})")
            for binary, mode in ((RUST, "eval"), (ARENA, "compile"), (PORT, "eval"),
                                 (PORT, "compile"), (RATTLE, "eval"), (RATTLE, "compile")):
                actual = output(binary, mode + suffix, path)
                compare(path, binary.name + "/" + mode + suffix, expected, actual)
                total += 1
            if dart is not None:
                compare(path, "sasso vs Dart Sass" + suffix, dart[i][j].encode(), expected)
    print(f"Matched {total} CSS outputs against Rust on {len(FILES)} files in both styles."
          + (" Dart Sass 1.104.1 matched all styles and files." if dart is not None else ""))


def compare(path, label, expected, actual):
    if expected != actual:
        i = next((i for i, (a, b) in enumerate(zip(expected, actual)) if a != b),
                 min(len(expected), len(actual)))
        raise SystemExit(f"{label} mismatch on {path.name}, byte {i}: "
                         f"{expected[i:i+80]!r} vs {actual[i:i+80]!r}")


def cases():
    for group, control, mode in (("eval", RUST, "eval"), ("port", PORT, "eval"),
                                 ("full", RUST, "compile"), ("arena", ARENA, "compile")):
        for path in FILES:
            yield group, path.stem, path, (control, mode), (RATTLE, mode)


if __name__ == "__main__":
    args = arguments()
    check()
    if args.bench:
        benchmark(args.cpu, args.rounds, cases(), "eval.json")
