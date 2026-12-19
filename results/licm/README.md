# Experiment 33 · Reusing loop-invariant assignments

**Reusing six statements saved 14,239 expression evaluations and about 3.56% of full-compile instructions on Bootstrap.** Reusing only the first map lookup cost slightly more instructions than experiment 30. Median user cycles fell by 2.9–3.4% with the full prefix in a separate four-way run. Elapsed time varied too much to claim a reliable Bootstrap speedup.

A long synthetic loop compiled 2.73–2.84× faster. Bulma never took the optimized path. Keep experiment 30 as the reference and use this as a targeted prototype. In Bulma, `generate-color-palette` rebuilds foreground colors from hue, saturation and foreground lightness inside the background loop. Measure repeated triples across backgrounds next. Existing color specializations already handle most luminance calls.

## What changed

[Experiment 32](../profile32/README.md) attributed about one fifth of Bootstrap user cycles to the interpreted body of `generate-utility`. Its `@each` loop repeatedly derives properties, a class name, a CSS variable name and pseudo-class states from one map. The following assignment reads its own previous `$infix`. That is where reuse must stop.

The [Rust prototype](../../licm/plan.rs) extends [experiment 30](../pathmemo/README.md). It applies to the statement evaluator and has no knowledge of Bootstrap names. Each dynamic loop needs at least two items and a leading assignment from a two-argument global `map-get`. The `first` mode reuses that assignment alone. The `prefix` mode recognizes up to eight leading statements. The `off` mode runs the same executable without planning.

* The only external input is a map. All other reads must refer to earlier unconditional writes to fresh loop locals. An optional single-branch conditional can update those locals. The expression check includes both arms of lazy calls and rejects user overrides, interpolation and unknown operations.
* The first iteration executes normally. Only after its prefix succeeds does the evaluator save the final value of each destination. Every hit restores those values before running the unrestricted suffix, which can overwrite them.
* A strong reference keeps the original map entries alive. A different allocation, a missing binding or a change to the evaluator's function version disables reuse for the remaining iterations. Even an equal replacement map can miss.
* Source maps, host functions, wildcard imports, dependency quieting and plain CSS stay on the existing path. This experiment does not specialize loops inside the separate user-function interpreter.

## Work avoided

The [observer](licm-counts.json) counts entries to `eval_expr_inner` across an entire compile. Existing specialized paths can bypass this function. Both CSS styles gave the same Bootstrap counts. The two active modes each captured 232 loops and replayed 1,090 iterations. Bulma, Font Awesome and the large stylesheet had no hits.

| Bootstrap mode | All expressions | if | map-get |
| --- | ---: | ---: | ---: |
| off | 188,344 | 13,456 | 10,686 |
| first | 187,254 | 13,456 | 9,596 |
| prefix, six statements | 174,105 | 9,096 | 8,513 |

## Full compiles

Pairs show CPU 9 / CPU 5. Wall ratios divide reference median time by candidate median time. Above 1 means faster. Instruction changes are relative to the same reference, with negative values indicating savings. All benchmarks compile expanded CSS.

| Workload | First vs exp. 30 | Prefix vs exp. 30 | First instructions | Prefix instructions |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap 5.3.8 | 1.00 / 1.08 | 0.96 / 1.05 | +0.23% | −3.56% |
| Bulma 1.0.4 | 1.07 / 1.02 | 0.98 / 0.99 | +0.45% | +0.45% |
| Font Awesome 6.7.2 | 0.96 / 0.99 | 1.07 / 0.93 | +0.20% | +0.20% |
| Large stylesheet | 1.02 / 1.01 | 0.96 / 0.89 | +0.05% | +0.05% |
| Stable, 1 × 1,024 | 1.08 / 1.01 | 2.84 / 2.73 | −3.16% | −58.02% |
| Stable, 512 × 2 | 0.92 / 1.06 | 1.15 / 1.19 | +3.08% | −3.85% |
| Replace after 768 | 1.03 / 1.08 | 1.72 / 1.88 | −2.15% | −42.45% |
| Replace after 1 | 1.11 / 1.03 | 1.01 / 1.12 | +0.69% | +0.73% |

Instruction columns summarize the two CPUs to within 0.01 percentage point. All [synthetic cases](../../licm/work.scss) emit 1,024 declarations. A replacement after iteration 768 permits 767 replays. A replacement after iteration one permits none. The two-item case pays for planning 512 times.

## Controlling for the binary and system load

A second comparison toggled the feature in **one executable**. The off mode itself added 0.38% instructions on Bootstrap relative to experiment 30. These results isolate the effect of the enabled path within the new binary.

| Prefix vs off | Wall ratio | Instructions |
| --- | ---: | ---: |
| Bootstrap | 1.019 / 0.979 | −3.93% |
| Bulma | 1.029 / 0.981 | +0.003% |
| Stable, 1 × 1,024 | 2.695 / 2.496 | −58.31% |
| Stable, 512 × 2 | 1.145 / 0.979 | −4.62% |
| Replace after 768 | 1.789 / 1.730 | −42.84% |
| Replace after 1 | 1.066 / 0.944 | +0.05% |

For a third check we interleaved all four modes and collected user cycles and instructions together. The table reports changes in median user cycles for the prefix mode. The spread on Bulma, where all three new modes perform the same evaluation, illustrates the noise in these measurements.

| Workload | vs exp. 30 | vs off | vs first |
| --- | ---: | ---: | ---: |
| Bootstrap | −3.37% / −2.89% | −1.28% / −7.07% | −2.08% / −2.75% |
| Bulma | +0.66% / −1.12% | −0.09% / +0.49% | +4.41% / −0.03% |

The cumulative prototype versus [stock sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a) measured 2.04 / 1.92× on Bootstrap, 3.81 / 3.41× on Bulma, 1.01 / 1.00× on Font Awesome and 1.10 / 1.08× on the large stylesheet. These comparisons include earlier experiments. The machine was shared and busy. Use within-run comparisons for the incremental effect.

## Behavior

* 249 Rust tests passed and one was ignored. Tests cover warning text and order, mapped output and mapped diagnostics. [Guard inputs](../../licm/guards.scss) exercise empty and one-item loops, destination overwrites, varying keys, outer bindings, shadowing and a mid-loop replacement. A [user function](../../licm/shadow.scss) replacing the global builtin runs its side effects every time.
* All three modes matched experiment 30 and stock for CSS and stderr on 137 inputs in both styles. The live Dart Sass 1.104.1 CSS check retains the [existing adjustments](../../tools/storage_bench.py) for compressed Bootstrap banner indentation and an empty custom property in `output_guards`. A [late error](../../licm/error.scss) matched Dart Sass's message and position in both styles.
* The [timing flags](licm-timed-spec.json) matched experiment 30 on 13,841 UTF-8 SCSS inputs per style and mode, including 10,724 successes and 3,117 errors. [Ordinary optimization](licm-spec.json) changed the byte-based stack guard's error column on four deeply nested fixtures, including with reuse disabled. The shifts were 676→715, 530→553, 703→742 and 529→552 on issues 221260, 221262, 221264 and 221292 respectively. All 24 observations are the same four inputs across three modes and two styles. Their [Dart Sass diagnostics](licm-overflow.json) already differ from the reference. This differential measures regressions against experiment 30.

## Reproduce

Measured 2026-12-19 on a shared AMD Ryzen AI MAX+ 395 running x86-64 Linux with Rust 1.100.1. The Rust builds use the scoped allocator and `-O -Cpanic=abort -Ccodegen-units=1`. Each process reads the entry file once and warms up once. Each compile parses, imports, evaluates and emits with fresh caches. CPU 5 reverses the workload order.

* The [pairwise harness](../../tools/licm_bench.py) runs five calibrated ABBA rounds per pair, seven for same-binary comparisons. The median uses ten or fourteen warmed samples per side. Linux perf counts user instructions in separate batches and subtracts a shorter batch to remove startup and warmup.
* The [four-way harness](../../tools/licm_cycles.py) reverses mode order on alternate passes over ten samples per mode. Each sample counts the full process including startup and three compiles. Its wall timer covers the two warmed compiles.

Run `python3 tools/licm_report.py` to verify the checked-in data. Fresh captures need GNU Make 4.3+, patch, Python 3.12+, Node, npm, Linux perf with user counters and a sibling sasso checkout containing the pinned revision or `SASSO_DIR`. Substitute available CPU IDs and run the benchmark commands serially.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j4 test-licm-units test-licm test-licm-spec test-licm-timed-spec
RUNTIME_PERF=1 make bench-licm BENCH_ARGS="--cpu 9 --rounds 5"
LICM_CONFIRM=1 RUNTIME_PERF=1 make bench-licm BENCH_ARGS="--cpu 5 --rounds 5"
LICM_CONTROL=1 RUNTIME_PERF=1 make bench-licm BENCH_ARGS="--cpu 9 --rounds 5"
LICM_CONTROL=1 LICM_CONFIRM=1 RUNTIME_PERF=1 make bench-licm BENCH_ARGS="--cpu 5 --rounds 5"
LICM_PAIRED=1 RUNTIME_PERF=1 make bench-licm BENCH_ARGS="--cpu 9 --rounds 7"
LICM_PAIRED=1 LICM_CONFIRM=1 RUNTIME_PERF=1 make bench-licm BENCH_ARGS="--cpu 5 --rounds 7"
make bench-licm-cycles BENCH_ARGS="--cpu 9 --rounds 5"
LICM_CONFIRM=1 make bench-licm-cycles BENCH_ARGS="--cpu 5 --rounds 5"
python3 tools/licm_report.py build
```

| Raw samples | CPU 9 | CPU 5 |
| --- | --- | --- |
| Experiment 30 | [main](licm.json) | [reverse](licm-confirm.json) |
| Stock | [main](licm-control.json) | [reverse](licm-control-confirm.json) |
| Same executable | [main](licm-paired.json) | [reverse](licm-paired-confirm.json) |
| Four-way | [main](licm-cycles.json) | [reverse](licm-cycles-confirm.json) |
