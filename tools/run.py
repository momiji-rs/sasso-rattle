"""Differential checks and paired timing of sasso kernels on Linux."""
import argparse
import io
import itertools
import json
import os
import platform
from pathlib import Path
from statistics import median
import subprocess as sp

from prepare import BUILD, PIN, ROOT

RUST = BUILD / "rust"
RATTLE = ROOT / "bazel-bin/replay/replay"
NAMES = {"s": "canonical_plain", "p": "selector::classify", "u": "push_unquoted",
         "v": "vlq_encode", "r": "ryu::format64"}
# Counts at PIN guard against accidentally timing partial or empty traces.
COUNTS = {
    "large": {"s": 6000, "u": 3200, "v": 83200, "r": 13007},
    "gate": {"s": 4476, "u": 98, "v": 98028, "r": 25723},
}


def frame(value):
    return str(len(value)).encode() + b"\n" + value


def records(data):
    stream = io.BytesIO(data)
    while header := stream.readline():
        n = int(header)
        value = stream.read(n)
        if n < 0 or len(value) != n or not header.endswith(b"\n"):
            raise ValueError("bad length-prefixed record")
        yield value


def edge_cases():
    # Input cases only. The Rust build supplies the expected output.
    words = [b"", "紅葉".encode(), b".a:hover", b"%a %b", b"a  b", b"a % b "]
    for length in (1, 2):
        words.extend(map(bytes, itertools.product(range(128), repeat=length)))
    (BUILD / "edge.s").write_bytes(b"".join(map(frame, words)))
    strings = ["", "a\n b", "a\x00b", "\n\n", "\ue000a", "\uf8ff ", "\U000f0000\t",
               "\U0010ffff", "🔥", "a\r\nb", "A\n  B", "\ud7ff\uf900"]
    (BUILD / "edge.u").write_bytes(b"".join(frame(s.encode()) for s in strings))
    deltas = {0, 2**32 - 1, 1 - 2**32}
    for shift in range(4, 32, 5):
        for offset in (-1, 0, 1):
            n = (1 << shift) + offset
            deltas.update((n, -n))
    (BUILD / "edge.v").write_text("".join(f"{x}\n" for x in sorted(deltas)))
    # format64's caller handles zero, NaN and infinity. Exercise every finite exponent.
    with (BUILD / "edge.r").open("w") as file:
        for exponent in range(2047):
            for mantissa in (0, 1, (1 << 52) - 1):
                bits = exponent << 52 | mantissa
                if bits:
                    print(bits, bits | (1 << 63), sep="\n", file=file)


def invoke(binary, mode, path, count):
    result = sp.run([binary, mode, path, str(count)], capture_output=True)
    if result.returncode:
        raise SystemExit(f"{binary} {mode} {path.name} exited {result.returncode}\n"
                         + result.stderr.decode(errors="replace"))
    return result.stdout, int(result.stderr) / count if count else 0


def check():
    if (BUILD / "sasso.commit").read_text().strip() != PIN:
        raise SystemExit("Stale inputs. Run make prepare.")
    edge_cases()
    total = 0
    for group in (*COUNTS, "edge"):
        for mode in "suvr":
            path = BUILD / f"{group}.{mode}"
            data = path.read_bytes()
            inputs = list(records(data)) if mode in "su" else data.splitlines()
            if group in COUNTS and len(inputs) != COUNTS[group][mode]:
                raise SystemExit(f"{path.name}: unexpected input count {len(inputs)}")
            reference, _ = invoke(RUST, mode, path, 0)
            expected = list(records(reference))
            if not inputs or len(inputs) != len(expected):
                raise SystemExit(f"{path.name}: invalid Rust output count")
            for candidate in ("sp" if mode == "s" else mode):
                actual, _ = invoke(RATTLE, candidate, path, 0)
                if actual != reference:
                    for i, (x, y) in enumerate(itertools.zip_longest(expected, records(actual))):
                        if x != y:
                            raise SystemExit(f"{group} {NAMES[candidate]} row {i+1}, input "
                                             f"{inputs[i:i+1]!r}: Rust={x!r}, Rattle={y!r}")
                    raise SystemExit("Unexpected output framing")
                total += len(inputs)
            print(f"ok  {group:5}  {NAMES[mode]:16}  {len(inputs):7}"
                  + ("  + proved scanner" if mode == "s" else ""))
    print(f"Passed {total:,} item comparisons.")


def original_cases():
    for group in COUNTS:
        for mode, name in NAMES.items():
            base = "s" if mode == "p" else mode
            yield group, name, BUILD / f"{group}.{base}", (RUST, base), (RATTLE, mode)


def benchmark(cpu, rounds, cases, filename):
    os.sched_setaffinity(0, {cpu})
    compiler = ROOT.parent.parent / "rattle/rattle/build/rattle"
    result = {
        "sasso": PIN,
        "rustc": sp.check_output([os.getenv("RUSTC", "rustc"), "-V"], text=True).strip(),
        "rattle": sp.check_output(["git", "-C", compiler.parent, "rev-parse", "HEAD"],
                                  text=True).strip(),
        "host": platform.machine(),
        "model": next(s.split(":", 1)[1].strip() for s in Path("/proc/cpuinfo").read_text()
                      .splitlines() if s.startswith("model name")),
        "cpu": cpu,
        "rounds": rounds,
        "measurements": [],
    }
    print(f"CPU {cpu}, {rounds} ABBA rounds. Median µs per replay, lower is better.")
    print("corpus  kernel                   Rust      Rattle     change")
    for group, name, path, first, second in cases:
        variants = (first, second)
        expected = b"".join(records(invoke(*first, path, 0)[0]))
        ref, a = invoke(*first, path, 16)
        out, b = invoke(*second, path, 16)
        if not ref or ref != out or ref != expected:
            raise SystemExit(f"{group}/{name}: warm-up mismatch")
        n = max(10, min(250_000, round(50_000_000 / max(1, min(a, b)))))
        samples = [[], []]
        for i in [0, 1, 1, 0] * rounds:
            output, elapsed = invoke(*variants[i], path, n)
            if output != ref or elapsed <= 0:
                raise SystemExit(f"{group}/{name}: invalid timed replay")
            samples[i].append(elapsed / 1000)
        x, y = map(median, samples)
        change = 100 * (y / x - 1)
        print(f"{group:6}  {name:20} {x:9.3f}   {y:9.3f}   {change:+7.1f}%", flush=True)
        result["measurements"].append({
            "group": group, "kernel": name, "iterations": n,
            "rust_us": samples[0], "rattle_us": samples[1], "change_pct": change,
        })
    (BUILD / filename).write_text(json.dumps(result, indent=2) + "\n")


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bench", action="store_true")
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    parser.add_argument("--rounds", type=int, default=4)
    args = parser.parse_args()
    if args.rounds < 1 or args.cpu not in os.sched_getaffinity(0):
        parser.error("choose a positive round count and an available CPU")
    return args


if __name__ == "__main__":
    args = arguments()
    check()
    if args.bench:
        benchmark(args.cpu, args.rounds, original_cases(), "results.json")
