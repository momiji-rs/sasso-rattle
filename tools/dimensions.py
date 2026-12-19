"""Compare rounding, leading-zero rules and CSS unit output on the same numbers."""
import io
import math
import struct

from prepare import BUILD, PIN, ROOT
from run import arguments, benchmark, frame, invoke, records

RUST = BUILD / "numbers"
PLAIN = ROOT / "bazel-bin/numbers/numbers"
PROVED = ROOT / "bazel-bin/numbers/numbers_proved"
# Number::write_css calls, then calls that actually need fractional formatting.
COUNTS = {"large": (14128, 7257), "gate": (16144, 5609)}


def dimensions(data):
    stream = io.BytesIO(data)
    while header := stream.readline():
        bits, size = map(int, header.split())
        value, = struct.unpack(">d", bits.to_bytes(8, "big"))
        unit = stream.read(size)
        if len(unit) != size or not math.isfinite(value):
            raise ValueError("invalid number trace")
        yield value, unit


def encode(value, unit):
    bits = int.from_bytes(struct.pack(">d", value), "big")
    return str(bits).encode() + b" " + frame(unit)


def edge_cases():
    # Neighbours around ties, carry across the decimal point, IEEE signed zero,
    # ECMA tie breaking, the i64 boundary and escaped units.
    units = [b"", b"px", b"%", b"\x7f", b"a\nb", "紅".encode()]
    for n in (0.0, 0.5, 1e-11, 5e-11, 0.0123456789, 0.30000000005, 0.99999999995,
              9.99999999995, 2154.15598416745, 657390374199289.25, 2.0**63):
        for v in (math.nextafter(n, -math.inf), n, math.nextafter(n, math.inf)):
            for unit in units:
                yield encode(v, unit)
                yield encode(-v, unit)
    for exponent in range(2047):
        for mantissa in (0, 1, (1 << 52) - 1):
            bits = exponent << 52 | mantissa
            value, = struct.unpack(">d", bits.to_bytes(8, "big"))
            yield encode(value, b"rem")
            yield encode(-value, b"rem")


def check(group, mode, path, candidates, captured=False):
    rows = list(dimensions(path.read_bytes()))
    reference, _ = invoke(RUST, mode, path, 0)
    expected = list(records(reference))
    if not rows or len(expected) != len(rows):
        raise SystemExit(f"{path.name}: Rust output count mismatch")
    if captured and reference != (BUILD / f"{group}.e").read_bytes():
        raise SystemExit(f"{group}: extracted Rust differs from Number::write_css")
    for binary in candidates:
        framed, _ = invoke(binary, mode, path, 0)
        if framed != reference:
            for index, actual in enumerate(records(framed)):
                if index >= len(rows) or actual != expected[index]:
                    raise SystemExit(f"{group}/{mode} {binary.name} row {index+1}, "
                                     f"input {rows[index:index+1]!r}, "
                                     f"Rust={expected[index:index+1]!r}, Rattle={actual!r}")
            raise SystemExit(f"{group}/{mode} {binary.name}: truncated output")
        # Timed runs append to a non-empty buffer. A carry must not touch a prefix.
        if invoke(binary, mode, path, 1)[0] != b"".join(expected):
            raise SystemExit(f"{group}/{mode} {binary.name}: append mismatch")
    print(f"ok  {group:6} {mode}  {len(rows):6} rows x {len(candidates)} implementations")
    return len(rows) * len(candidates)


def check_all():
    if (BUILD / "sasso.commit").read_text().strip() != PIN:
        raise SystemExit("Stale inputs. Run make prepare.")
    (BUILD / "edge.n").write_bytes(b"".join(edge_cases()))
    total = 0
    for group in (*COUNTS, "edge"):
        path = BUILD / f"{group}.n"
        for mode in "ec":
            total += check(group, mode, path, [PLAIN, PROVED], group in COUNTS and mode == "e")
        if group in COUNTS:
            rows = list(dimensions(path.read_bytes()))
            fractions = [(v, u) for v, u in rows if not v.is_integer()]
            if (len(rows), len(fractions)) != COUNTS[group]:
                raise SystemExit(f"Unexpected {group} trace size")
            subset = BUILD / f"{group}.frac"
            subset.write_bytes(b"".join(encode(v, u) for v, u in fractions))
            total += check(group, "r", subset, [PLAIN])
    print(f"Passed {total:,} numeric item comparisons.")


def cases():
    for group in COUNTS:
        subset = BUILD / f"{group}.frac"
        for mode, label in [("r", "Ryū"), ("e", "expanded")]:
            yield group, "fractions/" + label, subset, (RUST, mode), (PLAIN, mode)
        for mode, label in [("e", "expanded"), ("c", "compressed")]:
            for exe, suffix in [(PLAIN, ""), (PROVED, "/proof")]:
                yield group, label + suffix, BUILD / f"{group}.n", (RUST, mode), (exe, mode)


if __name__ == "__main__":
    args = arguments()
    check_all()
    if args.bench:
        benchmark(args.cpu, args.rounds, cases(), "numbers.json")
