# Experiment 35 · Fusing contrast calculations across Sass statements

**The paired plan removed 41,454 expression visits and 9,261 scope pushes in Bulma.** Switching it on in the same executable reduced full-compile user instructions by 2.23%. Median wall ratios were 0.997× and 1.021×. The larger 1.071× and 1.082× ratios against the earlier compiler include differences between builds.

With [experiment 34's color reuse](../shades/README.md) also enabled, the cumulative reduction reached **5.205% of Bulma instructions** against [experiment 30](../pathmemo/README.md). Keep experiment 30 as the framework reference. The largest positive and negative effects appeared on controlled loops.

## What ran

Bulma 1.0.4's `generate-color-palette` compares two color channels, conditionally marks the foreground as lighter, chooses the numerator and denominator of a contrast ratio and tests that ratio against a threshold. The existing compiler already has fast paths for channel comparison and division. This experiment tests the remaining work between them.

The [Rust plan](../../contrast/plan.rs) is prepared once per dynamic `@each` with at least two items. It recognizes at most eight leading assignments followed by a two-arm conditional. It contains no framework names, channel names, offsets or contrast thresholds.

1. Run the setup assignments once per iteration in the original order. User functions can still execute, warn or fail.
2. Check the current color module bindings, channel compatibility and the chosen division. The numerator and denominator must be sums of unitless literals or variables. Neither may read the boolean flag being assigned.
3. Commit only to existing bindings in the innermost loop frame. The false arm leaves the flag untouched. No writes happen during a failed match. Resume the interpreter at the first conditional on a miss.
4. Optionally test the computed ratio directly against a unitless literal. Execute a selected body in its own ordinary scope and run any remaining statements normally. Source maps, host functions, plain CSS and supports declarations keep the original path.

### Whole-compile counters

| Mode | Scope pushes | Expression visits | Statement list entries |
| --- | ---: | ---: | ---: |
| off | 22,460 | 240,705 | 42,271 |
| branch · fuse comparison and writes | 13,199 | 208,512 | 33,010 |
| pair · also consume the next threshold | 13,199 | 199,251 | 23,749 |
| colors · experiment 34 only | 22,460 | 230,871 | 42,271 |
| all · pair plus colors | 13,199 | 189,417 | 23,749 |

[Separate instrumentation](contrast-counts.json) found 441 matching loops. The first conditional took the true arm 4,410 times and the false arm 4,851 times. The next threshold admitted 1,674 pairs and skipped 7,587. No guard failed on Bulma. Both CSS styles gave the same counts. Bootstrap, Font Awesome and the large stylesheet had no matching loops.

## Full compiles

Pairs show CPU 9 / CPU 5. A wall ratio above one favors the candidate. Negative changes in instructions or cycles mean fewer events. The wall and instruction columns compare independent builds with experiment 30. The cycle column comes from a separate six-way run, also relative to experiment 30.

| Bulma mode | Wall ratio | User instructions | User cycles | Median peak RSS |
| --- | ---: | ---: | ---: | ---: |
| Experiment 30 | 1.000 | — | — | 45.79 MiB |
| off | 0.996 / 1.089 | +0.34% | +1.22% / +0.64% | 45.86 MiB |
| branch | 0.973 / 0.967 | −0.88% | −0.35% / −0.18% | 45.79 MiB |
| pair | 1.071 / 1.082 | −1.90% | +0.83% / −2.86% | 45.88 MiB |
| colors | 1.023 / 1.054 | −2.97% | −0.51% / −3.44% | 44.06 MiB |
| all | 1.027 / 1.050 | −5.205% | −4.54% / −4.34% | 44.08 MiB |

In one executable, `branch` versus `off` saved 1.22% of instructions. Extending that to `pair` saved 2.23%. Switching from `colors` to `all` saved 2.31% with wall ratios of 1.013 / 1.048. The disabled mode itself moved wall time against experiment 30. The workload ran on a busy, shared host. The instruction differences are much more repeatable than the timings.

| Combined vs [stock sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a) | Wall ratio | User instructions |
| --- | ---: | ---: |
| Bulma 1.0.4 | 3.78 / 3.30 | −78.93% |
| Bootstrap 5.3.8 | 2.01 / 1.97 | −63.12% |
| Font Awesome 6.7.2 | 1.06 / 0.97 | −1.55% |
| Large stylesheet | 1.02 / 1.05 | −6.31% |

The stock comparisons include earlier optimizations. Against experiment 30 the combined mode added under 0.1% instructions on each of the three workloads without matching loops.

## Break-even cases

Each [generated loop](../../contrast/work.scss) compares 1,024 color pairs, alternating white and black against gray. The default batch size is 32. Changing the threshold varies how often the ordinary body runs. The short case uses 512 two-item loops. The miss case uses a unitful operand.

| Pair vs experiment 30 | Wall ratio | Instructions | Pair vs off, same binary instructions |
| --- | ---: | ---: | ---: |
| Threshold never passes | 1.217 / 1.320 | −18.79% | −19.03% |
| Passes half the time | 1.327 / 1.223 | −17.43% | −17.67% |
| Always passes | 1.195 / 1.092 | −16.25% | −16.49% |
| Short, half pass | 1.089 / 1.027 | −10.17% | −10.70% |
| Every attempt fails | 0.861 / 0.850 | +19.13% | +18.91% |

### Should a failed match disable the plan?

The [follow-up build](../../tools/contrast_stop_source.py) compares retrying every iteration with stopping on the first guard miss until the next dynamic loop. Both policies execute the setup once per iteration. The comparison uses the paired plan without color reuse.

| Stop vs retry in one executable | Wall ratio | User instructions |
| --- | ---: | ---: |
| Bulma | 1.022 / 0.976 | within 0.01% |
| Half the thresholds pass, no misses | 1.000 / 0.972 | within 0.01% |
| All 32 iterations miss per loop | 1.157 / 1.185 | −15.38% |
| First iteration misses, next 31 eligible | 0.877 / 0.844 | +15.09% |

Against experiment 30, stopping reduced the all-miss overhead to +0.90% instructions. On the [recovery input](../../tools/contrast_stop.py), stopping forfeited 992 successful fusions. Neither policy wins on both. Test a two-consecutive-miss rule before choosing a default. The separate build matched experiment 30 on 139 inputs in both styles and on the [timing-flag differential](contrast-stop-spec.json). [Execution counts](contrast-stop-counts.json)

## Behavior

* 251 Rust tests passed and one was ignored. [Guard inputs](../../contrast/guards.scss) exercise setup side effects, warnings, a changing operand unit, an outer binding, writes in a threshold body and observable results afterward. A [custom module](../../contrast/_custom.scss) named `math` at the call site forces ordinary execution. A [late error](../../contrast/error.scss) matches Dart Sass 1.104.1's message and location in both styles. Mapped CSS, mapping data and mapped diagnostics are compared across modes.
* The [generated matrix](../../tools/contrast_matrix.py) combines three channel and space choices, four binding arrangements, three numeric pairs and four threshold forms. Of 144 loops, 108 matched structurally. Among their 324 iterations, 112 fused and 212 fell back. Both CSS styles matched Dart Sass byte for byte. [Matrix counters](contrast-matrix.json)
* All five modes matched experiment 30 and stock CSS and stderr for 138 inputs in both styles. The live Dart Sass CSS check retains the [two existing adjustments](../../tools/storage_bench.py) for Bootstrap's compressed banner and an empty custom property in `output_guards`.
* A separate [boundary case](../../contrast/boundary.scss) exposes an inherited difference. The quotient of 0.55 + 0.05 and 0.25 + 0.05 prints as 2. Stock sasso takes the branch testing whether that quotient exceeds 2. Dart Sass 1.104.1 skips it. All five modes preserve the stock behavior. The [captured outputs](contrast-counts.json) include this discrepancy separately from the 138-input comparison.
* The [timing flags](contrast-timed-spec.json) matched experiment 30 across 13,841 UTF-8 SCSS cases per style and mode, including 10,724 successes and 3,117 errors. With [ordinary optimization](contrast-spec.json) the byte-based stack guard moved the error column from 676 to 685 on issue 221260 and 703 to 712 on issue 221264. The same two shifts occurred in all five modes including `off`, in both styles. Those 20 observations concern two inputs where [Dart Sass](contrast-overflow.json) already differs from the reference.

## Reproduce

Measured 2026-12-19 on a shared AMD Ryzen AI MAX+ 395, x86-64 Linux with Rust 1.100.1. The Rust builds use the scoped allocator and `-O -Cpanic=abort -Ccodegen-units=1` for timing. The entry file is read once per process. Each compile parses, imports, evaluates and emits expanded CSS with fresh caches.

* [Pairwise comparisons](../../tools/contrast_bench.py) use five calibrated ABBA rounds and ten warmed samples per side. CPU 5 reverses the comparison order. Linux perf measures user instructions in separate processes, subtracting a shorter batch to remove startup and warmup.
* The [six-way comparison](../../tools/contrast_cycles.py) alternates command order over ten passes. User cycles and instructions include startup and three compiles per process. The timer covers two warmed compiles. A separate control build ran on other CPUs during part of the measurements.
* [Peak RSS](contrast-memory.json) is median Linux VmHWM over five single-compile processes per mode on CPU 9, measured while blocked on output.

Run `python3 tools/contrast_report.py` to verify the checked-in captures. Fresh captures need GNU Make 4.3+, patch, Python 3.12+, Node, npm, Linux perf with user counters and a sibling sasso checkout containing the pinned revision or `SASSO_DIR`. Choose available CPU IDs and run the benchmark commands serially.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j4 test-contrast-units test-contrast test-contrast-spec test-contrast-timed-spec
make test-contrast-matrix
make test-contrast-stop
RUNTIME_PERF=1 make bench-contrast BENCH_ARGS="--cpu 9 --rounds 5"
CONTRAST_CONFIRM=1 RUNTIME_PERF=1 make bench-contrast BENCH_ARGS="--cpu 5 --rounds 5"
CONTRAST_PAIRED=1 RUNTIME_PERF=1 make bench-contrast BENCH_ARGS="--cpu 9 --rounds 5"
CONTRAST_PAIRED=1 CONTRAST_CONFIRM=1 RUNTIME_PERF=1 make bench-contrast BENCH_ARGS="--cpu 5 --rounds 5"
CONTRAST_CONTROL=1 RUNTIME_PERF=1 make bench-contrast BENCH_ARGS="--cpu 9 --rounds 5"
CONTRAST_CONTROL=1 CONTRAST_CONFIRM=1 RUNTIME_PERF=1 make bench-contrast BENCH_ARGS="--cpu 5 --rounds 5"
make bench-contrast-cycles BENCH_ARGS="--cpu 9 --rounds 5"
CONTRAST_CONFIRM=1 make bench-contrast-cycles BENCH_ARGS="--cpu 5 --rounds 5"
make bench-contrast-memory BENCH_ARGS="--cpu 9 --rounds 5"
RUNTIME_PERF=1 make bench-contrast-stop BENCH_ARGS="--cpu 9 --rounds 5"
CONTRAST_CONFIRM=1 RUNTIME_PERF=1 make bench-contrast-stop BENCH_ARGS="--cpu 5 --rounds 5"
python3 tools/contrast_report.py build
```

| Raw samples | CPU 9 | CPU 5 |
| --- | --- | --- |
| Experiment 30 | [main](contrast.json) | [reverse](contrast-confirm.json) |
| Stock | [main](contrast-control.json) | [reverse](contrast-control-confirm.json) |
| Same executable | [main](contrast-paired.json) | [reverse](contrast-paired-confirm.json) |
| Six-way | [main](contrast-cycles.json) | [reverse](contrast-cycles-confirm.json) |
| Stop vs retry | [main](contrast-stop.json) | [reverse](contrast-stop-confirm.json) |
