# Experiment 42 · Can Sass interpolation avoid intermediate strings?

**A single string interpolation can reuse the source text.** The full candidate compiled the [repeated interpolation control](../../splice/raw.scss) **1.23×** as fast as [experiment 41's positional loop](../arguments/README.md) in longer batches. It won 19 of 20 passes. Bulma needed **10.18% fewer allocation requests** and **2.06% fewer user instructions** for the whole compile. Its wall time varied enough that a speedup remains unproven.

## What changed?

Each Rust build adds one change to the preceding build. The reference, `pos`, uses experiment 39's shared selectors with experiment 41's positional argument loop. It excludes the optional global argument buffer, the expression shortcuts and experiment 40's selector changes.

1. **`single`** reuses the existing `Rc<str>` when a single interpolation receives a string. Sass takes its raw text. The surrounding expression controls quotation. For example, a quoted variable inside an unquoted interpolation loses its quotes. The [shared string path](../../splice/shared.rs) also covers the interpolated value of an eligible declaration mixin. Lists, numbers, null and invalid CSS values still go through the checked serializer.
2. **`buffer`** reuses the evaluator's CSS buffer to assemble a shared string. For multiple pieces, it moves the buffer out before evaluating any expression. A nested call can then use its own buffer. Once the result owns its bytes, the evaluator keeps the larger available buffer for the next operation. The final copy to immutable storage remains.
3. **`append`** also reuses that buffer for eligible template functions and [writes nested helper results directly](../../splice/append.rs) into an enclosing string plan. The [generator](../../tools/splice_source.py) reuses the existing rendering logic and checks whether a helper was redefined. The CSS `var()` shortcut checks for newlines and non-ASCII characters only in its own output. If a later check fails, the partial result is discarded or cleared before reuse. No value is cached across calls.

### Where it applies

The untimed counter build records the following operations in `append`. Each cell shows calls and UTF-8 bytes contributed by their results. A helper can finish successfully before a later piece makes its parent fall back. These numbers describe operations, including nested ones, and should not be summed as bytes saved.

| Expanded input | Shared string | Multiple pieces | Buffered helper | Appended helper |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap 5.3.8 | 1,761 / 46,786 | 2,405 / 53,237 | 0 | 0 |
| Bulma 1.0.4 | 10,489 / 296,521 | 5,604 / 47,363 | 8,381 / 202,660 | 2,318 / 47,632 |
| Font Awesome 6.7.2 | 1,967 / 7,892 | 2,042 / 11,316 | 0 | 0 |
| Large stylesheet | 400 / 1,490 | 0 | 0 | 0 |

The counter also recorded 30 single non-string values on Bootstrap and 2,454 on Bulma. Their byte lengths were not collected. The [histograms](splice-counts.json) cover the compiler's shared-string sites and template plans. Experiment 41's 12,062 Bulma template arguments were counted at the argument collector, a different boundary.

## Full compilation results

Median user instruction changes against `pos` agreed to two decimal places on CPUs 9 and 5. Allocation counts and requested bytes come from separate scoped allocator builds. The last two columns compare `pos` with `append`.

| Input | `single` | `buffer` | `append` | Allocation requests | Requested bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bootstrap | −0.34% | −0.41% | −0.41% | 228,204 → 222,117 | −1.11% |
| Bulma | −1.37% | −1.61% | −2.06% | 424,460 → 381,247 | −4.62% |
| Font Awesome | −1.37% | −1.62% | −1.62% | 61,191 → 55,205 | −1.23% |
| Large stylesheet | −0.16% | −0.15% | −0.15% | 76,577 → 75,777 | −0.12% |
| Single string | −18.08% | −18.03% | −18.04% | 6,226 → 2,130 | −18.87% |
| [Multiple pieces](../../splice/join.scss) | +0.43% | −2.18% | −2.18% | 8,288 → 5,215 | −8.81% |
| [Composed helpers](../../plans/compose.scss) | −0.03% | −0.03% | −5.04% | 18,667 → 14,571 | −9.13% |

The single-string control uses 2,048 interpolations. Sharing the original text avoided exactly 4,096 allocation requests. In the composition control the change from `buffer` to `append` also saved 4,096 requests across 2,048 helper writes. The first two builds had no effect on that control's allocation count. In compressed mode `append` saved 0.40% of instructions on Bootstrap and 2.06% on Bulma.

[Peak RSS](splice-memory.json) is the median Linux VmHWM of five fresh processes per build and input on CPU 9. Bulma went from 40.82 to 39.30 MiB. Bootstrap went from 23.03 to 22.84 MiB. Small peak differences may be process noise. The evaluator can retain a large buffer until the end of a compile.

### Timing and the 10× target

Each ratio is the median of reference time or user cycles divided by the candidate's within each pass. Higher is faster. Pairs show CPU 9 / CPU 5. The first comparison includes all four variants. The second uses longer batches for the reference and final candidate and also measures [stock sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a).

| Expanded input | Wall vs pos, first | Wall vs pos, longer | Faster passes, longer | Cycles vs pos, longer | Wall vs stock, longer |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bootstrap | 1.034 / 1.150 | 1.022 / 1.022 | 12/20 | 1.018 / 1.025 | 2.137 / 2.402 |
| Bulma | 0.886 / 0.944 | 0.991 / 1.065 | 12/20 | 0.988 / 1.025 | 4.530 / 4.730 |
| Single string | 1.136 / 1.177 | 1.235 / 1.233 | 19/20 | 1.188 / 1.156 | 1.421 / 1.363 |

The machine was heavily loaded. Some builds and tests overlapped the first comparison. Expanded Bulma was slower on both CPUs in that comparison and the longer run split directions. Keep `append` as a candidate for string-heavy input. Its lower instruction count is reproducible, but a general framework speedup needs a quieter host.

The cumulative cycle ratios vs stock were 2.210 / 2.287 for Bootstrap and 4.434 / 4.484 for Bulma. Reaching 10× in user cycles would still require cutting roughly 77–78% of current Bootstrap cycles and 55–56% of Bulma cycles. Another local formatting optimization has limited scope. A larger target from the [earlier profile](../profile38/README.md) is repeated evaluation of Bootstrap's `generate-utility` mixin.

## Correctness

* All four builds matched stock sasso CSS and stderr on 169 inputs in both styles. Live Dart Sass 1.104.1 CSS checks retain the [existing two adjustments](../../tools/storage_bench.py) for the compressed Bootstrap banner and an empty custom property. None of the new inputs required adjustments.
* The [normal](splice-spec.json) and [timing](splice-timed-spec.json) builds matched experiment 41's `pos` on 13,841 UTF-8 SCSS cases per variant and style, including 10,724 successes and 3,117 errors. These comparisons preserve inherited differences from Dart Sass. Each candidate passed 257 Rust tests with one ignored.
* [Map tests](../../tools/splice_maps.py) compare CSS and VLQ mappings with Dart Sass in both styles. The matrix crosses 12 values and four interpolation forms. It also runs the previous 72 selector combinations and seven other fixtures, including [Unicode prefixes, fallback and helper replacement](../../splice/nested.scss) and [nested warnings, null and escaping](../../splice/values.scss). All four debug drivers agreed on full map JSON and diagnostics. They retain experiment 39's cleanup of debug verification tables.
* The [undefined variable](../../splice/error.scss) matched Dart Sass's message and location. The [invalid map interpolation](../../splice/invalid.scss) reproduced a known location difference. The message agrees, but the reference and all candidates report line 0, column 0 where Dart Sass reports line 4, column 14. [Captured diagnostics and digests](splice-maps.json)

## Reproduce

Measured on 2026-12-19 on an AMD Ryzen AI MAX+ 395 running x86-64 Linux and Rust 1.100.1. Timed binaries use the scoped allocator and `-O -Cpanic=abort -Ccodegen-units=1`. Each process reads its entry point once and runs one warmup compile. Every compile parses, evaluates and emits CSS with fresh evaluator state. The internal timer covers only warmed compiles. User counters include startup and warmup, divided by total compiles.

The harness alternates build order over ten passes per CPU and reverses the input and initial build order on the second CPU. The [four-way run](../../tools/splice_bench.py) uses three framework compiles and 32 single-string compiles per batch. The [stock comparison](../../tools/splice_stock.py) uses five Bootstrap, four Bulma and 48 single-string compiles per batch. All builds within a pass use the same iteration count.

| Captures | CPU 9 | CPU 5 |
| --- | --- | --- |
| Four builds | [first](splice-time.json) | [reverse](splice-time-confirm.json) |
| Longer batches with stock | [first](splice-stock.json) | [reverse](splice-stock-confirm.json) |

Run `python3 tools/splice_report.py` to check the published samples offline. For new measurements use [experiment 39's prerequisites](../segments/README.md#reproduce), choose available CPUs and run the benchmarks serially.

```sh
make -j6 test-splice test-splice-units test-splice-spec test-splice-timed-spec test-splice-maps
make bench-splice BENCH_ARGS="--cpu 9 --rounds 5"
SPLICE_CONFIRM=1 make bench-splice BENCH_ARGS="--cpu 5 --rounds 5"
make bench-splice-stock BENCH_ARGS="--cpu 9 --rounds 5"
SPLICE_CONFIRM=1 make bench-splice-stock BENCH_ARGS="--cpu 5 --rounds 5"
make bench-splice-memory BENCH_ARGS="--cpu 9 --rounds 5"
python3 tools/splice_report.py build
```
