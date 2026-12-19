# Experiment 27 · Where does compile time go after six rounds of evaluator changes?

Expressions remain the largest single cost in Bootstrap and Bulma. Even making expression evaluation free would give [experiment 26](../dimensions/README.md) only another **1.42× on Bootstrap** and **1.29–1.30× on Bulma** by user cycles, holding other work fixed. Style rules and extension together take around a fifth of both profiles. A separate probe found 152 Bootstrap and 130 Bulma selector lists worth testing for an earlier exit.

Download [the interactive model](model.html) and open it locally. Choose a workload, CPU and event, then adjust individual phases. The bars compare estimated work per compile on a common scale. The percentages show how each build spends its own budget.

## Matched full compiles

The earlier engine is [experiment 20](../bindings/README.md) in `expand` mode, the current engine in [experiment 21's audit](../audit/README.md). The later engine is experiment 26 in `single` mode with all six fusions. Both were remeasured alongside [stock sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). Ratios divide the reference median by the experiment 26 median. Each pair is CPU 9 / CPU 5.

| Expanded input | Wall vs stock | User cycles vs stock | Instructions vs stock | Wall vs exp. 20 | Cycles vs exp. 20 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bootstrap 5.3.8 | 2.08 / 2.03 | 2.15 / 2.16 | 2.75 / 2.75 | 0.99 / 0.97 | 1.00 / 1.06 |
| Bulma 1.0.4 | 2.88 / 3.40 | 3.15 / 3.27 | 3.91 / 3.91 | 0.98 / 1.04 | 1.03 / 1.06 |
| Font Awesome 6.7.2 | 1.08 / 0.95 | 1.07 / 1.03 | 1.03 / 1.03 | 1.01 / 0.94 | 0.99 / 0.97 |
| Large stylesheet | 1.16 / 1.13 | 1.13 / 1.11 | 1.08 / 1.08 | 1.11 / 1.04 | 1.01 / 1.00 |
| Heavy `@extend` | 1.15 / 1.05 | 1.06 / 1.03 | 1.10 / 1.10 | 1.02 / 0.97 | 0.99 / 0.97 |
| Outer writes | 8.91 / 11.39 | 10.65 / 10.94 | 14.92 / 14.92 | 0.87 / 0.91 | 0.92 / 0.93 |

From experiment 20 to 26, user instructions fell **6.30% on Bootstrap** and **7.75% on Bulma** on both CPUs. Elapsed times showed no consistent gain across the two frameworks. Outer writes slowed on both CPUs relative to experiment 20 despite a substantial cumulative speedup over stock.

## Exclusive user-cycle shares

Each cell gives experiment 20 → experiment 26, in percent. Each sample belongs to the innermost marked phase under `compile`. The nine rows partition the samples. Rounding may affect totals.

| Phase | Bootstrap 9 | Bootstrap 5 | Bulma 9 | Bulma 5 |
| --- | ---: | ---: | ---: | ---: |
| Parse and validate | 11.0 → 11.7 | 10.7 → 11.3 | 6.3 → 6.6 | 6.1 → 6.8 |
| Expressions | 31.8 → 29.6 | 31.9 → 29.4 | 27.1 → 23.2 | 27.1 → 22.5 |
| Builtins | 4.2 → 4.0 | 4.1 → 3.8 | 6.0 → 6.7 | 5.7 → 6.3 |
| Functions and mixins | 9.3 → 9.7 | 9.3 → 9.6 | 15.6 → 16.1 | 15.0 → 16.2 |
| Statements, declarations and modules | 13.7 → 13.9 | 13.3 → 13.5 | 17.0 → 18.2 | 16.9 → 17.8 |
| Style rules | 7.8 → 7.9 | 7.7 → 8.3 | 6.7 → 7.0 | 6.7 → 7.3 |
| Apply extensions | 13.4 → 14.1 | 13.5 → 14.1 | 11.5 → 12.1 | 12.2 → 12.4 |
| Emit CSS | 5.0 → 5.3 | 5.4 → 5.6 | 5.5 → 5.7 | 5.7 → 5.9 |
| Pipeline | 3.8 → 3.9 | 4.2 → 4.4 | 4.1 → 4.5 | 4.5 → 4.8 |

The separate instruction samples support the direction of the expression change. Multiplying sampled shares by ordinary-build instruction counts gives roughly 90 million → 76–78 million instructions on Bootstrap and 144–145 million → 112–113 million on Bulma. A larger share in a different phase can simply reflect the smaller denominator.

Function and mixin ancestors appear in 50–54% of later framework stacks. Counting all their descendants as dispatch overhead would double-count work such as evaluating expressions. Argument binding and callable frame entry and exit alone account for 1.5–1.9% on Bootstrap and about 1.1% on Bulma. Other scope operations can still be charged to their callers. Fast builtin paths that stay inside expression evaluation are included in expressions.

## A specific opportunity in selector processing

The [allocation and call counters](hotspots-traffic.json) reproduced all 12 experiment 21 baseline records exactly across six inputs and two styles. Per expanded compile, evaluator entries fell from 245,530 to 188,344 on Bootstrap and 407,229 to 341,989 on Bulma. Total requested bytes only fell 0.38% and 0.52%. Extension requests held at 4.56 MB and 9.97 MB respectively, the largest individual allocation category in each framework. These are cumulative allocator requests, not live memory.

The [untimed selector observer](../../tools/hotspots_selectors.py) follows the rewrite pass. Counts matched across both styles. A rule that reaches the extension algorithm may still come out unchanged.

| Decision | Bootstrap | Bulma |
| --- | ---: | ---: |
| Rules visited | 2,544 | 4,233 |
| Empty plan without placeholders | 0 | 2,283 |
| Skipped by the existing single-selector check | 2,036 | 1,550 |
| Served by a plan cache | 17 | 6 |
| Parsed | 491 | 394 |
| Found independent after parsing | 369 | 270 |
| Entered the extension algorithm | 122 | 124 |

For all 369 and 270 independent rules, rendering each parsed selector reproduced its raw text. Among these rules, **152 and 130** had multiple entries that each passed the existing [negative target check](../../output/selector.rs). This is 31% and 33% of parsed rules. The probe only checks those lists after confirming independence. It cannot establish that applying the test earlier is correct on arbitrary Sass.

**Next experiment.** Test that check on each entry of multi-selector lists before joining and parsing them. Preserve line breaks and fall back on any unsupported syntax, possible target or placeholder. Verify canonical rendering, compressed output and source maps. Measure the cost of scanning lists that still need parsing. This opportunity affects only part of the extension phase. Even halving the combined style-rule and extension cost would yield around 1.11–1.13× over experiment 26.

## The 10× target

The model uses median stock cycles divided by experiment 26 cycles as the starting ratio. For a group with share `p` made `k` times faster, divide the starting ratio by `1 − p + p/k`. The evaluator group includes expressions, builtins, calls, statements, style rules and extension. Parsing, validation, serialization and pipeline work stay fixed.

| Input | Measured cycles ratio | Model with 10× evaluator | Model with free evaluator |
| --- | ---: | ---: | ---: |
| Bootstrap | 2.15 / 2.16 | 7.48 / 7.42 | 10.31 / 10.17 |
| Bulma | 3.15 / 3.27 | 12.58 / 12.71 | 18.83 / 18.71 |
| Font Awesome | 1.07 / 1.03 | 2.68 / 2.50 | 3.22 / 2.98 |
| Large stylesheet | 1.13 / 1.11 | 4.69 / 3.04 | 7.24 / 3.77 |
| Heavy `@extend` | 1.06 / 1.03 | 6.72 / 6.14 | 16.52 / 13.68 |

Bootstrap sits very close to the model's ceiling. Small changes to sampling or fixed costs can move that ceiling below 10×. Bulma would need about 5.4–5.6× across the entire evaluator. These are hypothetical cycle ratios. There is no measured 10× framework speedup.

## Measurement and reproduction

Measured 2026-12-19 on a busy shared AMD Ryzen AI MAX+ 395 running x86-64 Linux and Rust 1.100.1. [Ordinary drivers](../../tools/hotspots.py) use `-O -Cpanic=abort -Ccodegen-units=1` and the scoped allocator. Each process reads the entry once and repeats fresh expanded compiles with imports. Six calibrated samples per executable alternate the launch order. CPU 5 reverses workloads and starting order. Elapsed time excludes startup and warmup. Linux perf stat includes both and divides counts by the number of compiles including the warmup.

[Stack builds](../../tools/audit_source.py) preserve frame pointers and keep the same boundaries out of line as experiment 21. [Linux perf](../../tools/audit_stacks.py) samples user cycles and user instructions in separate runs at a period of 180,001 events. Of 48 traces, the smallest had 4,728 samples rooted in `compile`. Each retained at least 95.9% of samples. Stack builds changed median instruction counts by +3.0% to +5.5% and median cycles by −7.7% to +5.4% compared with the ordinary drivers. Inlining, tail calls, stack truncation and shared-host scheduling limit precision. The model applies sampled shares to ordinary-build totals as an estimate.

The ordinary, stack and allocation builds for each experiment matched stock CSS and stderr on 110 successful inputs in both styles. Stock CSS was checked against Dart Sass 1.104.1 with the [two inherited adjustments](../../tools/storage_bench.py) for compressed Bootstrap banner indentation and the empty custom property in `output_guards`. The extra selector probe checked CSS against experiment 26 on the six measured workloads in both styles. This profiling experiment does not change compiler behavior or run the full Sass specification suite.

Run `python3 tools/hotspots_report.py` to check the published captures and the embedded data. Fresh runs require GNU Make 4.3+, patch, Python 3.12+, Rust 1.100.1, Node, npm, Linux perf with user event and call-chain access and a sibling sasso checkout containing the pin, or set `SASSO_DIR`. Choose two available CPUs and run the captures serially.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j4 hotspots
make test-hotspots test-hotspots-selectors
make bench-hotspots BENCH_ARGS="--cpu 9 --rounds 3"
HOTSPOTS_CONFIRM=1 make bench-hotspots BENCH_ARGS="--cpu 5 --rounds 3"
python3 tools/hotspots_report.py build --write
```

[Timings 9](hotspots-time-9.json) · [Timings 5](hotspots-time-5.json) · [Stack samples 9](hotspots-stacks-9.json) · [Stack samples 5](hotspots-stacks-5.json) · [Allocation counts](hotspots-traffic.json) · [Selector decisions](hotspots-selectors.json)
