# Experiment 41 · How much work can argument handling avoid?

**Use the positional loop as the next experimental baseline.** It cut full-compile instructions by 0.50% on Bootstrap and 0.55% on Bulma. Recycling a second argument buffer reduced allocation traffic but had mixed effects on instructions. Neither experiment established a consistent wall-time gain.

## What gets evaluated?

All variants start from [experiment 39's `thin` build](../segments/README.md). This keeps [experiment 40's selector changes](../finish/README.md) out of the measurement. Each comparison compiles SCSS through the Rust parser, evaluator and CSS emitter.

Two separate instruments measure this work. A [counter build](../../arguments/leaves.rs) records argument shape, available vector capacity and expression visits. A second build counts allocation requests inside the scoped allocator. The innermost marked phase owns an allocation. In particular, the argument collector's exclusive totals exclude visits to the ordinary expression evaluator and nested functions. [All counts](arguments-counts.json)

| Expanded input | Plain positional calls / collector calls | Binder buffer too small | Other buffer too small | Leaf visits / expression visits |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap 5.3.8 | 13,096 / 13,156 | 218 | 9,803 | 67,230 / 188,344 |
| Bulma 1.0.4 | 17,493 / 17,718 | 3,468 | 1,586 | 66,006 / 134,407 |
| Font Awesome 6.7.2 | 2,435 / 2,435 | 2 | 2,309 | 16,788 / 23,124 |
| Large stylesheet | 5,200 / 5,200 | 1 | 4,800 | 22,009 / 38,812 |
| [Nested user calls](../../arguments/calls.scss) | 2,048 / 2,048 | 1,025 | 0 | 9,218 / 13,314 |

The collector is `eval_call_args_inner`. A plain call has no keyword or splat and needs no source map definition spans. Empty argument lists qualify. The binder path covers functions, mixins and content blocks. It already reuses a small buffer. Other callers start with a fresh vector. Growth counts compare capacity with argument count before reserving space on the plain path. Some Sass calls bypass this collector entirely. For example, an existing module builtin path handled 11,780 Bulma arguments in stack storage.

## First comparison

* **`pos`** checks the whole argument shape once. The [positional loop](../../arguments/positional.rs.in) reserves the same space as before and evaluates arguments from left to right. Calls that need definition spans, named arguments or splats use the original loop.
* **`args`** adds a short path for numbers, booleans, null, plain text and resolved variables in the argument collector and the small module builtin path. Each variable read uses the current scope and preserves the existing slash conversion. Missing bindings, interpolated templates and other expressions use the full evaluator. The stack check still runs on successful leaf reads.
* **`wide`** moves the same short path to every `eval_expr` entry. The counter build uses this policy. Its leaf counts include expressions outside arguments. No values are cached across evaluations.

Median changes in full-compile user instructions against `thin` are shown below. Both logical CPUs agreed to two decimal places. Negative values mean fewer instructions.

| Input | `pos` | `args` | `wide` |
| --- | ---: | ---: | ---: |
| Bootstrap | −0.50% | −0.32% | +1.32% |
| Bulma | −0.55% | −0.24% | +0.38% |
| Font Awesome | −0.39% | −0.22% | +0.45% |
| Large stylesheet | −0.52% | −0.34% | +0.56% |
| Nested user calls | −1.93% | −1.32% | +0.27% |
| Bootstrap compressed | −0.50% | −0.32% | +1.31% |
| Bulma compressed | −0.55% | −0.24% | +0.38% |

The positional loop used fewer instructions in all 112 matched passes. The broader shortcut increased instructions in all 112, even though 49% of Bulma expression visits and 73% of Font Awesome visits took it. Most leaf cases already have short implementations. The extra dispatch before the main evaluator has a cost on every miss.

## Second comparison · Recycling a global argument buffer

The [`scratch` build](../../tools/arguments_scratch.py) adds one empty vector to each evaluator on top of `pos`. A plain call outside the binder with one to three arguments takes that vector before evaluating the first argument. A nested call cannot access the outer vector. On the ordinary global dispatch return path, after deprecation reporting, the evaluator clears the values and retains the larger of the available buffers up to a capacity of three. Early returns and errors may discard the buffer. No value survives into the next call.

| Expanded input | Collector allocations, pos → scratch | Total allocation change | Instructions vs thin | Instructions vs pos |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap | 10,211 → 1,731 | −3.72% | −0.669% | −0.173% |
| Bulma | 5,947 → 4,449 | −0.35% | −0.514% | +0.037% |
| Font Awesome | 2,311 → 19 | −3.75% | −0.650% | −0.266% |
| Large stylesheet | 4,801 → 3 | −6.27% | −0.833% | −0.318% |
| [Nested CSS calls](../../arguments/global.scss) | 3,072 → 1,537 | −5.62% | −2.010% | +0.030% |

The positional loop alone left allocation counts unchanged. Recycling removed 83.05% of the collector's allocations on Bootstrap, but those savings represented 3.72% of the whole compile. Reallocation requests rose from 85 to 138 in the collector. The nested CSS control alternates argument counts, including calls that exceed the limit. It went from zero to 512 reallocations and copied 40,960 bytes while growing buffers.

### Variability and the 10× goal

Ratios are median reference divided by candidate within each pass. Higher is faster. Columns show CPU 9 / CPU 5. The first two rows come from the first comparison. The remaining rows use the separate buffer comparison.

| Candidate vs thin | User cycles | Wall time | Faster wall passes |
| --- | ---: | ---: | ---: |
| Bootstrap, pos | 1.005 / 1.002 | 1.093 / 1.009 | 10/16 |
| Bulma, pos | 1.011 / 1.011 | 1.311 / 1.036 | 12/16 |
| Bootstrap, scratch | 0.985 / 0.977 | 0.869 / 0.988 | 7/16 |
| Bulma, scratch | 1.016 / 1.016 | 1.139 / 1.619 | 9/16 |
| Nested CSS calls, scratch | 1.036 / 0.992 | 1.062 / 0.970 | 10/16 |

The shared host was heavily loaded. Some benchmarks overlapped compilation and tests. Repeating the same `pos` comparison on CPU 9 changed Bulma's wall ratio from 1.311 to 0.824 with the same instruction change. There is no reliable framework wall-time gain here. This round did not remeasure cumulative speed against stock.

For the [10× goal](../profile38/README.md), the next experiment should look at the work inside arguments. Bulma supplied 12,062 template arguments on the plain binder path. A useful next measurement is the cost of formatting interpolated values and copying their bytes into the final string. The buffer experiment shows why reducing allocation counts alone is a weak predictor of elapsed time.

## Correctness and limitations

* The reference and all four variants matched stock sasso's CSS and stderr on 165 inputs in expanded and compressed modes. Live Dart Sass 1.104.1 CSS checks retain [two prior adjustments](../../tools/storage_bench.py) for Bootstrap's compressed banner and an empty custom property. The [argument guards](../../arguments/guards.scss) exercise ordered mutations, defaults, shadowing, keywords, splats and content blocks. [Nested warnings](../../arguments/late.scss) also exercise diagnostic ordering.
* [Ordinary](arguments-spec.json) and [timing](arguments-timed-spec.json) builds matched experiment 39 across 13,841 UTF-8 SCSS cases per variant and style, including 10,724 successes and 3,117 errors. This differential retains existing Dart Sass differences. Each variant passed 257 Rust tests with one ignored.
* [Source map tests](../../tools/arguments_maps.py) checked 72 selector combinations and seven other fixtures. Both styles matched Dart Sass's CSS and VLQ mappings. All five map drivers agreed on full map JSON and diagnostics. The late missing target and [undefined argument](../../arguments/error.scss) matched Dart Sass's message and start location. The drivers retain the debug assertion table cleanup from experiment 39.
* A [separate case](../../arguments/single.scss) shows an existing difference when inspecting a nested one-element rest list. Stock and all four variants put an extra pair of parentheses around the list. [Captured CSS, diagnostics and digests](arguments-maps.json) include the Dart Sass and stock spellings. This case is outside the 165-input comparison.

## Reproduce

Measured 2026-12-19 on an AMD Ryzen AI MAX+ 395 under x86-64 Linux using Rust 1.100.1. The generator starts from [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a) with the changes through experiment 39. The original checkout stays untouched.

The [harness](../../tools/arguments_bench.py) alternates build order for eight passes per CPU and reverses input order and initial build order on the second CPU. Each process reads its entry point once and performs one warmup compile. Timers measure only warmed compiles, with fresh evaluator state each time. Counter totals include startup and warmup, divided by the number of compiles. Batches use the same iteration count across builds for a given input within each comparison. Timed builds use the scoped allocator and `-O -Cpanic=abort -Ccodegen-units=1`.

| Raw samples | CPU 9 | CPU 5 |
| --- | --- | --- |
| Positional loop and leaves | [first](arguments-time.json) | [reverse](arguments-time-confirm.json) |
| Buffer recycling | [first](arguments-scratch.json) | [reverse](arguments-scratch-confirm.json) |

Run `python3 tools/arguments_report.py` to check the published results offline. Fresh measurements use [experiment 39's prerequisites](../segments/README.md#reproduce) and two available CPUs. Run the benchmarks serially.

```sh
make -j6 test-arguments test-arguments-units test-arguments-spec test-arguments-timed-spec test-arguments-maps
make bench-arguments BENCH_ARGS="--cpu 9 --rounds 4"
ARGUMENTS_CONFIRM=1 make bench-arguments BENCH_ARGS="--cpu 5 --rounds 4"
make bench-arguments-scratch BENCH_ARGS="--cpu 9 --rounds 4"
ARGUMENTS_CONFIRM=1 make bench-arguments-scratch BENCH_ARGS="--cpu 5 --rounds 4"
python3 tools/arguments_report.py build
```
