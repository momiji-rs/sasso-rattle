# Experiment 12 · Smaller Sass values and direct arithmetic

**Reducing `Value` from 64 to 40 bytes mostly saved memory.** On Bulma 1.0.4 the smaller layout lowered peak process RSS from 72.1 to 63.1 MiB relative to [experiment 11](../templates/README.md). It saved 1.05% of user instructions. A separate numeric path saved a further 2.53% on Bulma and 0.45% on Bootstrap 5.3.8.

With all earlier optimizations and the new numeric path enabled, a fresh process compiled Bulma **2.29–2.61×** as fast as unmodified sasso on this host. Relative to experiment 11 alone, the ratio was **1.02–1.24×**. The results leave a large gap to 10×. The strongest case for adopting the smaller representation is lower memory demand on large stylesheets. The extra allocations also have a measurable downside.

## What changed

The [source builder](../../tools/value_source.py) patches disposable copies of the Rust template build. These are the [observed sizes](value-sizes.json) in bytes on rustc 1.100.1 for x86-64 Linux. All variants keep a 32-byte number inline and use the same scoped allocator.

| Build | Change from previous row | Value | (String, Value) | (Value, Value) |
|---|---|---:|---:|---:|
| base | Experiment 11 template plan | 64 | 88 | 128 |
| wide | [Share colors with Rc](../../values/color.patch) | 56 | 80 | 112 |
| middle | [Box the quotient of a slash value](../../values/slash.patch) | 56 | 80 | 112 |
| small | [Box calculation trees, function references and keyword vectors](../../values/rare.patch) | 40 | 64 | 80 |
| numeric | [Direct operations on unitless operands](../../values/numeric.rs) | 40 | 64 | 80 |

Color and slash payloads each occupied 56 bytes in the baseline. Changing only colors still reduced the measured enum size. Rust can use spare bit patterns to represent variants, so adding a fixed tag size to the largest payload is an unreliable predictor. Boxing the slash quotient alone after that saved zero bytes. The last layout bundles several changes, so this test cannot attribute their combined effect to any single field. The sizes exclude allocations behind pointers.

An [untimed clone counter](../../values/census.rs) counted 481,234 `Value::clone` calls in one expanded Bulma build. Strings accounted for 228,108, numbers 192,179 and colors 31,290. These counts include reference-count increments. They do not measure bytes copied or moves. [Full counters](value-counts.json) also record expression results from the baseline and successful specializations from a separate numeric build.

The numeric version reads two unitless literals or ordinary lexical variables directly into `f64` operands. It handles addition, subtraction, multiplication, Sass modulo and four ordered comparisons. It leaves equality, short-circuit logic, units, calls and other expressions in the regular evaluator. The fast path ran 38,479 times on Bulma, 17,159 times on Bootstrap and 735 times on Font Awesome Free 6.7.2. The generated `large` input had zero hits and ran about 4.5% slower on both runs. Adding a guard can cost time even when it never succeeds.

## Fresh processes

The [process harness](../../tools/value_process.py) starts the Rust driver for each individual compilation. It alternates engine order, takes ten wall-time samples and collects three separate high-water RSS samples per engine. Each cell shows medians on logical CPUs 9 and 5. The wall timer includes startup, file reads, compilation, output to the null device and exit. The OS file cache was left intact. No compiler state crosses processes. [Run A](value-process-9.json) and [run B](value-process-5.json) include the raw samples.

| Project | Build | Wall ms A / B | Peak MiB A / B |
|---|---|---:|---:|
| bulma | stock | 186.37 / 245.87 | 107.98 / 108.01 |
| bulma | base | 88.70 / 109.58 | 72.05 / 72.11 |
| bulma | wide | 80.73 / 106.53 | 68.14 / 68.16 |
| bulma | middle | 74.56 / 105.40 | 68.17 / 68.15 |
| bulma | small | 71.78 / 109.77 | 63.09 / 63.06 |
| bulma | numeric | 71.52 / 107.41 | 63.04 / 63.11 |
| bootstrap | stock | 56.97 / 92.40 | 41.49 / 41.49 |
| bootstrap | base | 54.36 / 75.37 | 44.04 / 44.21 |
| bootstrap | wide | 47.84 / 72.15 | 43.42 / 43.46 |
| bootstrap | middle | 52.31 / 76.28 | 43.46 / 43.51 |
| bootstrap | small | 49.08 / 76.65 | 41.89 / 41.90 |
| bootstrap | numeric | 45.81 / 75.12 | 41.90 / 41.88 |
| fontawesome | stock | 7.92 / 12.49 | 11.91 / 11.92 |
| fontawesome | base | 7.26 / 11.51 | 11.94 / 11.95 |
| fontawesome | wide | 7.03 / 12.40 | 11.79 / 11.85 |
| fontawesome | middle | 7.26 / 10.80 | 11.86 / 11.82 |
| fontawesome | small | 7.29 / 12.63 | 11.64 / 11.56 |
| fontawesome | numeric | 7.13 / 10.59 | 11.59 / 11.59 |
On Bootstrap, moving from base to small reduced peak memory by 4.9–5.2%. The final process still used about 1% more memory than stock. The two runs had different levels of contention. Compare variants within a run and avoid interpreting small differences in elapsed time as reliable speedups.

## Full compilations within one process

The [paired benchmark](../../tools/value_bench.py) keeps only the input text in memory between iterations. Every compile builds the parser, importer, evaluator and CSS again. **Wide, middle and small use base as the comparison. Numeric uses small** to isolate arithmetic dispatch. The four indirect rows all use base. Speed divides baseline time by candidate time. A negative instruction delta means less work.

| Workload | Change | Speed A / B | User instructions A / B |
|---|---|---:|---:|
| bulma | wide | 1.050× / 1.055× | +0.72% / +0.72% |
| bulma | middle | 0.993× / 1.042× | -0.24% / -0.24% |
| bulma | small | 1.016× / 1.115× | -1.05% / -1.05% |
| bulma | numeric | 1.028× / 1.070× | -2.53% / -2.53% |
| bootstrap | wide | 1.023× / 1.028× | +0.57% / +0.57% |
| bootstrap | middle | 1.045× / 1.025× | +0.38% / +0.38% |
| bootstrap | small | 1.025× / 1.038× | -0.25% / -0.25% |
| bootstrap | numeric | 1.035× / 1.003× | -0.45% / -0.45% |
| fontawesome | small | 0.988× / 0.954× | -0.22% / -0.22% |
| fontawesome | numeric | 1.014× / 1.012× | -0.65% / -0.65% |
| large | wide | 1.034× / 1.061× | +0.91% / +0.91% |
| large | middle | 1.034× / 1.134× | +0.19% / +0.19% |
| large | small | 1.049× / 0.941× | -0.20% / -0.20% |
| large | numeric | 0.957× / 0.956× | -0.06% / -0.06% |
| arithmetic | small | 1.041× / 0.983× | -1.26% / -1.26% |
| arithmetic | numeric | 1.040× / 1.068× | +0.41% / +0.41% |
| repeat | small | 1.006× / 1.093× | -0.35% / -0.35% |
| unique | small | 1.033× / 1.110× | -1.27% / -1.27% |
| large_map_literal | small | 0.975× / 0.966× | -0.52% / -0.52% |
| indirect | wide | 1.005× / 1.006× | +0.31% / +0.31% |
| indirect | middle | 1.013× / 1.114× | -0.10% / -0.10% |
| indirect | small | 0.904× / 1.037× | +1.49% / +1.49% |
| indirect | numeric | 1.023× / 0.861× | +0.87% / +0.87% |
[Run A](value.json) and [run B](value-confirm.json) report six samples per side, interleaved in ABBA order. User instructions come from differencing two perf runs to remove startup and priming. The [indirection control](../../values/indirect.scss) emphasizes calculations, first-class functions and argument lists. Its [counters](value-controls-counts.json) recorded 2,500 calculation, 1,000 function and 1,000 argument-list clones. Small used 1.49% more instructions in [both](value-indirect-9.json) [runs](value-indirect-5.json). This cost matters when deciding which fields to box.

## Correctness and a separate modulo finding

All four builds passed 227 compiler unit tests with one ignored each. The 23 main fixtures and the extra indirection fixture matched unmodified sasso CSS and stderr in expanded and compressed modes. They matched Dart Sass 1.104.1 CSS apart from the known eight whitespace bytes in compressed Bootstrap's first comment. The separate interpolation matrix checked 324 pairs. The [guard fixture](../../values/guards.scss) includes slash spelling, first-class functions, forwarded keywords, shadowed variables, units and a function with side effects.

A [numeric matrix](../../tools/value_matrix.py) evaluated 16 × 16 operand pairs with ten operators. Every timed build matched stock sasso on all 2,560 expressions. Of those, 2,048 took the direct path in the numeric build. **Stock sasso differed from Dart Sass on 27 modulo results.** For example, `13 % 0.025` emitted `0` in sasso and `0.025` in Dart Sass. The [captured differences](value-matrix.json) include the two output digests per style.

The existing expression computes a floored quotient and subtracts its product. Rounding the quotient can erase a fractional remainder. A [separate untimed experiment](../../tools/value_remainder.py) uses the nonnegative floating-point remainder and then adjusts for negative divisors. The order matters for operands with very different magnitudes. That build matched both Dart Sass outputs for the matrix and preserved stock CSS and stderr on the other 24 fixtures. It changes only the evaluator's modulo helper in a disposable copy. No upstream files changed. The experiment does not establish equivalence for all floating-point inputs or other Sass math operations.

## Reproduce

Measured 2026-12-19 on a shared Ryzen AI MAX+ 395. Use the pinned Rust toolchain, GNU Make 4.3+, GNU patch, Linux, Python 3.12+, Node and npm. Use a sibling checkout containing [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a) or set `SASSO_DIR`. Adjust the CPU IDs for your system. Omit `RUNTIME_PERF=1` when counters are unavailable.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j4 values test-values-units
make test-values test-value-matrix
RUNTIME_PERF=1 make bench-values BENCH_ARGS="--cpu 9 --rounds 3"
VALUE_CONFIRM=1 RUNTIME_PERF=1 make bench-values BENCH_ARGS="--cpu 5 --rounds 3"
for cpu in 9 5; do
  RUNTIME_PERF=1 python3 tools/value_controls.py --bench --cpu "$cpu" --rounds 3
  python3 tools/value_process.py --cpu "$cpu" --rounds 5
done
```
