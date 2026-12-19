# Experiment 43 · Which parts of a Sass loop can run just once?

Reusing two groups of map reads and skipping a string update saved **about 5.1% of user instructions on Bootstrap 5.3.8** compared with [experiment 42](../splice/README.md). With just Bootstrap's Utilities API and its prerequisites, the saving reached **12.07%**. The full stylesheet ran **1.02–1.05×** as fast in the four-way comparison and **1.06–1.07×** in longer batches. The gain is specific to eligible loops. Font Awesome ran slower in both comparisons with the previous build.

## What repeats in `generate-utility`?

[Experiment 33](../licm/README.md) stopped at a statement that reads and writes `$infix`. The new [Rust evaluator](../../utility/plan.rs) looks beyond that statement. It recognizes AST structure without checking paths, mixin names, variable names or the generated CSS. The [generator](../../tools/utility_source.py) starts from experiment 42's `append` build. Each variant adds one change.

1. **`prefix`** ports the [earlier recognizer](../../licm/plan.rs) to the current evaluator. It captures the result of up to eight leading statements that read one input map and fresh locals. In Bootstrap, six statements compute four locals. Every later iteration restores them because the rest of the loop can write to any of them.
2. **`split`** executes the next two variable declarations, then checks the input map and function version again. A single false `@if map-get(...)` and up to eight following literal-key reads can now be reused. In Bootstrap these are the responsive font size condition and the CSS variable, local variable and RTL settings. A true condition runs its scoped body and disables this second optimization. A changed map resumes at the conditional without repeating side effects in the two declarations.
3. **`stable`** can also skip the first of those two declarations. Its expression must use only the string itself, restored locals and a short list of pure operations. The first assignment must preserve both the string and its quotation. Each hit checks the live string again. Removing one hyphen from `---start` changes the value, so that assignment continues to execute. The second declaration still runs on every row.

The first row runs in source order. A strong reference keeps the original map entries alive. A different allocation or changed function version ends reuse. Empty and single-item loops, host functions, wildcard imports, source maps, dependency quieting and plain CSS stay on their existing paths. The separate user-function interpreter is unchanged.

## Work saved

Both Bootstrap entries captured 232 loops and reused the prefix 1,090 times. The condition was true in two loops. The other 230 loops reused three map reads, one condition and one unchanged string update on **1,080 rows**. The [instrumented builds](utility-counts.json) count visits to `eval_expr_inner`. Specialized paths can bypass that entry point.

| Expanded input | Expression visits before → after | Allocation requests before → after | Peak RSS in MiB before → after |
| --- | ---: | ---: | ---: |
| Bootstrap | 188,344 → 163,299 | 222,117 → 218,583 | 22.79 → 22.74 |
| Utilities API | 104,491 → 79,446 | 72,366 → 68,832 | 10.91 → 10.92 |
| Bulma | 134,407 → 134,407 | 381,247 → 381,247 | 39.28 → 39.26 |

Bootstrap visits to `map-get` fell from 10,686 to 4,193. Visits to `if` fell from 13,456 to 8,016. The second group of saved values costs one extra vector per eligible loop. The prefix alone saved 3,764 allocations and the full plan saved 3,534. [Peak memory](utility-memory.json) barely changed across five fresh processes per variant.

## Full compiles against experiment 42

The first three columns show CPU 9's change in user instructions relative to `append` for each column. The last two columns compare `stable` with `append` on logical CPUs 9 / 5. A ratio above one is faster. Each ratio is the median of ten paired reference / candidate samples. Expanded output is the default below.

| Input | Prefix | Split | Stable | Wall ratio | User cycle ratio |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bootstrap | −3.706% | −4.792% | −5.125% | 1.022 / 1.046 | 1.022 / 1.027 |
| Utilities API | −8.794% | −11.303% | −12.065% | 1.147 / 1.138 | 1.151 / 1.153 |
| 1,024 rows | −2.935% | −22.650% | −28.938% | 1.391 / 1.445 | 1.468 / 1.419 |
| Map changes on row 513 | −1.029% | −10.707% | −13.793% | 1.137 / 1.072 | 1.179 / 1.137 |
| Bulma 1.0.4 | +0.117% | +0.113% | +0.113% | 0.973 / 1.096 | 0.958 / 0.999 |
| Font Awesome 6.7.2 | +0.131% | +0.125% | +0.125% | 0.904 / 0.870 | 1.021 / 0.958 |
| Large stylesheet | −0.026% | +0.015% | +0.015% | 0.666 / 0.984 | 1.005 / 0.999 |
| Bootstrap compressed | −3.692% | −4.773% | −5.105% | 0.965 / 1.094 | 1.020 / 1.040 |
| Utilities API compressed | −8.811% | −11.325% | −12.089% | 1.174 / 1.141 | 1.124 / 1.132 |

The [synthetic control](../../utility/work.scss) increments a counter on every row. When that same function changes the global map on row 513, only 511 rows replay the second group. Both versions match Dart Sass, including the counter and the newly active branch.

On full Bootstrap, `split` won 14 of 20 wall comparisons against `append`, and `stable` won 12. Skipping the string update saved another 0.33 percentage points of instructions, with no clear wall advantage over `split`. Keep both as targeted candidates.

### Workloads with no hits

Bulma, Font Awesome and the large stylesheet recorded zero captures. We followed up with longer batches, running the same `append` executable before and after `stable` on each pass. The large stylesheet's 0.666 ratio did not repeat. Against the two reference samples it measured 0.993 and 1.086 on CPU 9, then 0.967 and 0.993 on CPU 5. Font Awesome stayed below one against both references on both CPUs (0.947–0.985). Its two identical reference runs themselves gave ratios of 1.068 / 0.984. Treat the possible slowdown as unresolved on this heavily loaded host. The instruction overhead of 0.125% was consistent.

## Distance to 10×

Longer expanded batches include [stock sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). The stock ratios include the earlier compiler experiments. Bulma has no eligible loops here.

| Input | Stable vs append, wall | Stable vs stock, wall | Stable vs stock, cycles |
| --- | ---: | ---: | ---: |
| Bootstrap | 1.071 / 1.056 | 2.270 / 2.455 | 2.327 / 2.287 |
| Bulma | 1.014 / 1.039 | 4.781 / 4.791 | 4.642 / 4.547 |
| Utilities API | 1.024 / 1.177 | 1.568 / 1.542 | 1.559 / 1.619 |

A 10× improvement in user cycles would require removing another **77%** of current Bootstrap cycles or **54–55%** of Bulma cycles. The [earlier profile](../profile38/README.md) shows why expression optimizations alone have limited reach. A useful next measurement would isolate the cost of rule construction, selector processing and emission in the remaining utility loop body. Any fused implementation would need to preserve ordering and `@extend` visibility.

## Correctness

* Across 176 inputs and two styles, all four regular drivers matched stock CSS and stderr. The [live Dart Sass 1.104.1 check](../../tools/storage_bench.py) retains two known adjustments for the compressed Bootstrap banner and an empty custom property. The seven added inputs needed no adjustments.
* [Normal](utility-spec.json) and [timed](utility-timed-spec.json) builds matched experiment 42 on all 13,841 UTF-8 SCSS cases in each style, including 10,724 successes and 3,117 errors. These are regression checks against the prior compiler. The [deep recursion probes](utility-overflow.json) preserve the independent Dart observations. Each variant passed 257 Rust tests with one ignored.
* The [live map check](../../tools/utility_maps.py) covers 48 loop combinations, 72 selector combinations, [string changes and true branches](../../utility/updates.scss) and a [user override](../../utility/override.scss). CSS and VLQ mappings matched Dart Sass in both styles. The four debug drivers agreed on full map output and diagnostics. Two late errors also matched Dart's messages and locations with and without source maps. [Digests and error locations](utility-maps.json)

## Reproduce

Measured on 2026-12-19 on x86-64 Linux, AMD Ryzen AI MAX+ 395, Rust 1.100.1. Timed binaries use the scoped allocator and `-O -Cpanic=abort -Ccodegen-units=1`. Each process reads the entry once. The timer covers warmed parse, evaluation and emission with a new compiler state each time. User-mode counters include startup and one warmup compile. Builds and tests overlapped some measurements. [The harness](../../tools/utility_bench.py) alternates build order and reverses the initial order and case sequence on CPU 5.

| Raw samples | CPU 9 | CPU 5 |
| --- | --- | --- |
| Four variants | [first](utility-time.json) | [reverse](utility-time-confirm.json) |
| Longer batches with stock | [first](utility-stock.json) | [reverse](utility-stock-confirm.json) |
| Duplicate reference | [first](utility-control.json) | [reverse](utility-control-confirm.json) |

Run `python3 tools/utility_report.py` for the offline checks. To regenerate, follow [experiment 39's setup](../segments/README.md#reproduce) and choose two available CPUs.

```sh
make -j6 test-utility test-utility-units test-utility-spec test-utility-timed-spec test-utility-maps
for target in bench-utility bench-utility-stock bench-utility-control; do
  make "$target" BENCH_ARGS="--cpu 9 --rounds 5"
  UTILITY_CONFIRM=1 make "$target" BENCH_ARGS="--cpu 5 --rounds 5"
done
make bench-utility-memory BENCH_ARGS="--cpu 9 --rounds 5"
python3 tools/utility_report.py build
```
