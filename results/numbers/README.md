# Experiment 02 · CSS numbers and units

**Does the speed difference survive decimal rounding and unit formatting?** On these inputs it does. For example, in run B, processing 7,257 fractional values from `large` took 230 µs in Rust and 217 µs in Rattle for Ryū alone. With rounding and units, those same values took 348 µs and 321 µs respectively.

## Median time relative to Rust

Each row compares a Rattle executable with the Rust baseline on the same inputs. Negative values mean less elapsed time. [Run A](2026-12-19-a.json) and [run B](2026-12-19-b.json) contain all samples in microseconds, along with the iteration counts and toolchain versions.

| Operation | large A | large B | gate A | gate B |
|---|---:|---:|---:|---:|
| Fractions · Ryū only | −5.6% | −5.8% | −12.8% | −12.5% |
| Fractions · expanded with units | −7.9% | −7.8% | −17.1% | −15.7% |
| All · expanded | −11.4% | −11.5% | −19.7% | −18.6% |
| All · expanded with proved decision | −11.3% | −11.1% | −18.6% | −18.4% |
| All · compressed | −10.6% | −9.7% | −16.6% | −16.4% |
| All · compressed with proved decision | −10.9% | −9.3% | −16.3% | −16.2% |

Both Rattle builds were close on these runs. They were measured separately against Rust. The table cannot isolate a verification overhead. Neither build times the whole compiler.

## Inputs and controls

- We captured the value bits, unit bytes and emitted text on the finite, unitless or single-unit path of [Number::write_css](https://github.com/momiji-rs/sasso/blob/e7d331a41739d2db008e5f58fa3f92bb03ccae2a/core/src/value.rs#L1696-L1712). Complex units and non-finite values go through `calc()` and are excluded.
- The first two rows replay identical non-integer inputs, 7,257 from `large` and 5,609 from `gate`. The last four rows also include integers and signed zeros where present, for totals of 14,128 and 16,144 respectively. [Experiment 01](../README.md) sampled Ryū calls across the compiler, so its input mix differs.
- [The driver](../../numbers/src/main.rs) calls the extracted `push_num` and `push_unit_escaped` functions directly. Expanded Rust replay must match the captured text byte for byte. Compressed replay uses the same inputs from the expanded trace with the compressed writer enabled. The Rust replay supplies the reference for this second style.
- Checks include 12,678 additional edge inputs covering decimal ties, neighbouring floats, the signed 64-bit boundary, all finite binary exponents and control characters in units. The two Rattle builds must match both individual outputs and the result of appending to a shared buffer. Edge cases are excluded from timings.
- Each run passed 184,666 item comparisons. This counts both builds in both styles on 42,950 inputs plus one Ryū comparison on 12,866 fractional inputs. The reference is sasso 0.23.3. These checks make no claim of Dart Sass parity.

## Proof boundary

The [Rattle function](../../rounding/src/lib.rt) receives the bytes after the decimal point and returns one of three decisions. With at most ten bytes, keep the fraction. Otherwise discard the suffix and carry exactly when the first discarded digit is at least five.

The [AnTT specification](../../rounding/specs/Lib.antt) uses optional lookup at index ten and compares twice the digit value to ten. [The proof](../../rounding/proofs/Lib.antt) covers safe indexing, termination and agreement with that decision for every byte slice. Its interpretation as decimal rounding assumes ASCII digits. Replacing `>=` with `>` fails on byte 53, the character `5`. The proof does not cover Ryū, propagation of a carry, trimming, compression or the unit writer.

## Reproduction

Follow the [setup instructions](../../README.md#reproduce-the-experiment). Both runs used an AMD Ryzen AI MAX+ 395 on Linux x86-64, Rust 1.100.1 and Rattle `3237c1496`. Each row has 12 process samples per implementation, alternating Rust, Rattle, Rattle, Rust six times on CPU 11.

```sh
make test mutation
make bench-numbers BENCH_ARGS="--cpu 11 --rounds 6"
```

Choose an available CPU on your machine. Save `build/numbers.json` before the next run.
