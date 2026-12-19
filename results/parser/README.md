# Experiment 03 · SCSS parsing

[Run A](2026-12-19-a.json) · [Run B](2026-12-19-b.json) · [Build profiles](2026-12-19-build.json) · [Reproduction setup](../../README.md#reproduce-the-experiment)

**Keep Rust as the parser baseline.** With default allocators, Rattle had lower median times on eight of nine inputs in both runs. With sasso’s scoped allocator enabled in Rust, that count fell to three. Two map workloads still favored Rattle, while `large` was within 2%. The largest map saved 25–26% in parse time but increased incremental resident memory from 213 to 267 KiB per tree. Selector lists took 32–35% longer than Rust with the arena. The results support investigating map parsing separately before considering a broader port.

## Time to parse and drop one stylesheet

Changes are relative to each row's paired Rust control. Negative means less elapsed time. Each cell shows runs A / B. The arena columns use the allocator installed by the sasso CLI.

| Input | Default Rattle vs Rust | Rattle with verified cursor vs Rust | Default Rattle vs Rust with arena |
|---|---:|---:|---:|
| `main` | -8.2% / -11.6% | -8.8% / -10.6% | +12.5% / +12.7% |
| `large` | -12.7% / -21.6% | -17.1% / -25.1% | -0.5% / -1.9% |
| `each_map` | -23.8% / -25.2% | -15.6% / -20.8% | -10.2% / -10.7% |
| `extend_heavy` | -4.4% / -12.1% | -7.9% / -13.0% | +13.6% / +12.9% |
| `large_map_literal` | -33.4% / -33.8% | -24.3% / -31.4% | -26.2% / -25.2% |
| `legacy_deprecations` | -13.2% / -15.4% | -14.5% / -16.9% | +6.0% / +16.5% |
| `module_calls` | -19.8% / -20.4% | +6.8% / -19.1% | +3.8% / +1.6% |
| `selector_lists` | +29.1% / +7.8% | +18.9% / +0.2% | +34.7% / +32.3% |
| `user_functions` | -16.8% / -17.2% | -13.2% / -16.7% | +8.7% / +7.0% |

[The driver](../../parsebench/src/main.rs) reads one SCSS file, enters the stack guard, warms up once and times repeated calls to `parser::parse` including destruction of the result. In the arena control a fresh sasso scope surrounds each iteration and resets after the tree is dropped. Every row uses six Rust–Rattle–Rattle–Rust rounds on CPU 4, giving 12 process samples per toolchain per run. We compare medians. The host was shared. Small differences and changes of sign deserve little weight. The cursor rows compare against a separate Rust run, so subtracting two columns cannot isolate the runtime cost of the contract.

Each file is parsed independently. The measurements exclude file I/O, module loading, evaluation, selector extension, CSS emission and debug formatting. For example, the parser sees the source loop in `large.scss` once. It never expands 400 components. No measurement here establishes a speedup for compiling SCSS to CSS.

## Memory per additional live syntax tree

| Input | Source bytes | Live trees added | Rust KiB | Rattle KiB | Rattle with verified cursor KiB |
|---|---:|---:|---:|---:|---:|
| `main` | 2321 | 2048 | 18.37 | 18.77 | 18.77 |
| `large` | 9303 | 256 | 123.30 | 140.98 | 140.98 |
| `each_map` | 2036 | 2048 | 13.13 | 17.60 | 17.60 |
| `extend_heavy` | 10699 | 320 | 101.45 | 113.09 | 113.09 |
| `large_map_literal` | 41103 | 128 | 213.03 | 267.12 | 267.09 |
| `legacy_deprecations` | 758 | 4096 | 9.34 | 9.91 | 9.91 |
| `module_calls` | 1282 | 3072 | 13.95 | 13.83 | 13.83 |
| `selector_lists` | 25046 | 256 | 125.83 | 145.33 | 145.31 |
| `user_functions` | 1428 | 2048 | 16.85 | 16.74 | 16.74 |

For each [fixture](../../tools/parser_bench.py), we reserve the outer vector, keep one tree alive, read Linux `Rss` from `/proc/self/smaps_rollup`, retain additional trees from the same source, then read it again. The table reports the median RSS increase per extra tree across both runs (six fresh processes). This includes allocator behavior, reuse and page rounding. It measures neither exact heap allocation nor peak compiler RSS. The scoped allocator is designed to reset after compilation and is excluded from this retention test.

The separate `make layout` check reports 32 bytes in Rust and 40 bytes in Rattle for `Expr`, and 80 versus 88 for `Stmt`. Sizes alone cannot predict the total cost of a tree, which includes variable-length payloads and shared references.

## Checks and proof boundary

[The generator](../../tools/parser_source.py) extracts [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a/core/src/parser) from Git. It copies the complete SCSS parser directory, scanner and stack guard, brings over the required value helpers and adds debug derives for inspection. We omit the AST size assertions and retain the shape of the unused builtin dispatch cache with a placeholder reference. Arena pause calls do nothing in default-allocator builds. Only the Rust arena control links sasso’s allocator.

The Rust default build supplies the reference. The Rust arena build and both Rattle builds match its complete debug dumps on 195 benchmark inputs and 77 diagnostic fixtures. All 272 parse successfully. For each we append a CRLF, Unicode selector and one of six incomplete constructs. All three candidates also match the Rust error dumps, including positions, on all 272 malformed inputs. These comparisons cover the printed representation. They do not establish Dart Sass equivalence.

The second Rattle build replaces the position update in `Scanner::bump` with [a total function](../../cursor/src/lib.rt). Its [AnTT contract](../../cursor/specs/Lib.antt) specifies the next line and column for any pair of `u32` coordinates and any Unicode scalar. LF increments the line and resets the column to 1. Every other scalar advances the column. Increments saturate at the maximum coordinate. Setting the new column to 0 fails the proof. The contract covers one step. It leaves tokenization, backtracking and the grammar to differential tests.

## Verified build cost

With Rattle and the standard library already built, the complete application build took **9.93 seconds** at the median of three runs (9.79–10.42 s). Bazel reported median times of 6.08 s for the parser executable’s theorem action and 3.21 s for its verdict action. The latter includes native code generation. The [profiling script](../../tools/parser_profile.py) builds the cursor and parser together in a new temporary package each time. Actions can overlap. These timings cover building the verified executable, including the harness and debug printers. They cannot isolate proof overhead or account for the initial toolchain bootstrap.

## Reproduce

After [setup](../../README.md#reproduce-the-experiment), run the following commands. Save `build/parser.json` after each run to preserve both samples.

```sh
make bench-parser BENCH_ARGS="--cpu 4 --rounds 6"
make profile-parser
make mutation
```
