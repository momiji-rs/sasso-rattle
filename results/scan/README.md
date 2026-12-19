# Experiment 36 · Scanning a Sass map before binding locals

**Bulma 1.0.4 used 11.47% fewer full-compile instructions than [experiment 35](../contrast/README.md).** In 40 longer paired samples, 34 finished faster and 37 used fewer CPU cycles. Median paired speedups were 1.106× and 1.091×. A shorter five-way run moved in the opposite direction on both CPUs.

Against unmodified sasso 0.23.3, the complete experimental Rust evaluator reached **4.30–4.54× on Bulma**. This includes the earlier experiments. The new optimization matched no loops in Bootstrap, Font Awesome or the large synthetic stylesheet. Keep [experiment 30](../pathmemo/README.md) as a framework reference and use `rows` as the next Bulma candidate. A 10× whole-compile result remains out of reach on these inputs.

## Where the work went

Bulma's palette generator walks 21 foreground shades for each background. Most pairs fail a contrast threshold. The interpreter still has to decide which ones qualify, but a failed pair has no observable need for six local variables if the entire calculation is pure.

The [Rust implementation](../../scan/plan.rs) extends the existing plan for two consecutive conditionals. It accepts a two-variable map loop with four fresh assignments, a channel comparison that selects one of two ratios, and a final threshold test. The matcher checks the syntax, variables and resolved functions. It preserves the four addition constants and their order. It encodes no Bulma identifiers or threshold values.

| Mode | Work per eligible item | Bulma instructions vs experiment 35 | Wall ratio vs same binary with scan off, CPU 9 / 5 |
| --- | --- | ---: | ---: |
| `off` | Run experiment 35 with all its optimizations | +0.00% | 1.000 / 1.000 |
| `eager` | Calculate directly, write all six locals | −6.71% | 1.075 / 0.866 |
| `lazy` | Write only for selected pairs | −9.07% to −9.08% | 0.996 / 1.063 |
| `rows` | Also reuse each foreground color, channel and score | −11.47% | 1.127 / 1.047 |

The first step uses the existing numeric HSL path. The score must already be available in the eligible user function's color cache. The scan never calls Sass speculatively. A failed check or missing result hands the current item and the remaining suffix to experiment 35. Earlier iterations stay committed.

One table per evaluator holds up to 64 entries for the most recent eligible map. Larger maps can still use `lazy`. The key checks map identity, hue bits and unit, saturation bits, color space, channel and callable identity. The evaluator holds the map and a weak reference to the callable and validates its lexical dependencies. The background and baseline are read separately. After a selected body runs in its normal scope, all inputs are rechecked before the next item. This also covers nested scans replacing the table.

[Iteration counts](scan-counts.json) were identical in expanded and compressed mode.

* 441 loops contained 9,261 pairs. The scan handled 9,122 (98.5%). Seven cache misses sent 139 items through the earlier path.
* The scan built 441 rows and reused 8,681. The table was initialized or replaced 21 times.
* 7,523 failed thresholds avoided **45,138 local writes** compared with `eager`. Allocation counts were not measured. The selected body ran 1,599 times on the scan and 75 on the fallback, preserving all 1,674 executions.
* Expression visits fell from 189,417 to 152,929. Each scanned pair removed four visits. Statement execution calls (23,749) and scope pushes (13,199) were unchanged.

## Full compilation

Ratios divide reference time by candidate time. Larger is faster. Pairs list logical CPUs 9 and 5. Instruction changes use user-mode counters. Each comparison was measured directly.

| Input | Reference | Wall ratio | Instructions |
| --- | --- | ---: | ---: |
| Bulma | Experiment 35 | 1.179 / 1.054 | −11.47% |
| Bulma | Same executable, `off` | 1.127 / 1.047 | −11.47% |
| Bulma expanded | Experiment 30 | 1.165 / 1.145 | −16.08% |
| Bulma compressed | Experiment 30 | 1.136 / 1.141 | −16.11% |
| Bootstrap expanded | Experiment 30 | 1.114 / 0.887 | +0.12% |
| Bootstrap compressed | Experiment 30 | 0.834 / 1.112 | +0.12% |
| Bulma | Stock | 4.301 / 4.539 | −81.35% |
| Bootstrap 5.3.8 | Stock | 2.171 / 2.140 | −63.11% |
| Font Awesome 6.7.2 | Stock | 0.973 / 1.073 | −1.53% |
| Large | Stock | 1.093 / 1.112 | −6.31% |

Against experiment 35 the unmatched cases added 0.004–0.029% instructions. Their wall ratios ranged from 0.938 to 1.182. With no plan matches, these shifts give a sense of the noise on the shared host. Median [peak RSS](scan-memory.json) for Bulma was 44.07 MiB in both builds.

### Why run longer batches?

With two timed compiles per process and five modes interleaved, `rows` took 22.08% and 2.73% longer on Bulma than experiment 35. User cycles **rose** 7.15% and 3.27% despite a repeatable 11.47% instruction reduction. The same run moved Bootstrap cycles by +26.83% and −5.28%.

A follow-up isolated the two Bulma builds, increased the timed batch to 12 compiles and alternated their order. Each row below covers 20 pairs. The ratio of medians compares the two distributions. The median paired ratio compares adjacent samples first.

| CPU | Wall ratio of medians | Median paired wall ratio | Faster pairs | Change in median cycles | Pairs with fewer cycles |
| --- | ---: | ---: | ---: | ---: | ---: |
| 9 | 1.209× | 1.106× | 18/20 | −7.79% | 20/20 |
| 5 | 1.114× | 1.091× | 16/20 | −10.22% | 17/20 |

All 40 pairs used fewer instructions. The longer run supports a real gain on this workload. Batch length, interleaving and host load all changed, so the data cannot isolate the cause of the short-run reversal.

## Controlled loops

The [fixture](../../scan/work.scss) repeats one map and exposes both selected and observable function calls. The usual case has 50 batches of 21 entries. These are complete compiles of small, loop-heavy inputs against experiment 35.

| Input | Scanned / total | Table reuses | Wall ratio | Instructions |
| --- | ---: | ---: | ---: | ---: |
| No pair selected | 1,029 / 1,050 | 1,008 | 5.683 / 6.012 | −85.12% |
| One third selected | 1,029 / 1,050 | 1,008 | 2.993 / 2.802 | −66.88% |
| All selected | 1,029 / 1,050 | 1,008 | 1.583 / 1.619 | −32.76% |
| Two entries, all selected | 1,048 / 1,050 | 1,046 | 1.353 / 1.336 | −19.62% |
| 65 entries | 975 / 1,040 | 0 | 1.690 / 1.730 | −44.09% |
| Function with a global write | 0 / 1,050 | 0 | 0.970 / 0.941 | +1.29–1.30% |

With no selections, `lazy` alone reached 3.359× and 3.351×. The table made the largest difference when there was little other work. A global write in the [score function](../../scan/_score.scss) prevented reuse on all 50 invocations of the loop and exposed the cost of checking eligibility.

## Correctness and scope

* Four modes matched experiment 35 and stock CSS and stderr for [148 inputs](scan-counts.json) in both styles. Live Dart Sass 1.104.1 CSS checks retain the [two existing adjustments](../../tools/storage_bench.py) for Bootstrap's compressed banner and an empty custom property in `output_guards`. The [late error](../../scan/error.scss) matched Dart Sass's message and start position.
* The [matrix](../../tools/scan_matrix.py) covers three channel choices, two score functions, four changes to outer inputs and three thresholds. It emits all six bindings on selected iterations. Both CSS styles matched Dart Sass byte for byte across 72 combinations. Of 1,080 iterations, 1,062 scanned and 738 reused a row. The table reset 108 times. [Matrix counters](scan-matrix.json)
* [Targeted tests](../../scan/checks.rs) cover warning order, mutations, mapped CSS, source maps and mapped errors. Source maps, host functions, plain CSS and supports declarations bypass the optimization. A pre-existing outer variable for any setup assignment disqualifies the loop. Other fixtures switch functions and run nested scans. The Rust test binary passed 253 tests with one ignored.
* In [ordinary builds](scan-spec.json) and [timing builds](scan-timed-spec.json), each mode agreed with experiment 35 on 13,841 UTF-8 SCSS cases per style, including 10,724 successes and 3,117 errors. This is a differential check against the previous evaluator. It preserves known differences from Dart Sass, including the [threshold boundary](../contrast/README.md#behavior).

## Reproduce

Measured 2026-12-19 on a shared AMD Ryzen AI MAX+ 395 running x86-64 Linux with Rust 1.100.1. The [generator](../../tools/scan_source.py) extends a copy of the previous compiler. Timing builds use the scoped allocator and `-O -Cpanic=abort -Ccodegen-units=1`. Each process reads its entry file once. Each compile parses, imports, evaluates and emits CSS with fresh evaluator state. Timings use expanded output unless specified.

* [Pairwise runs](../../tools/scan_bench.py) use five calibrated ABBA rounds with ten warmed samples per side. CPU 5 reverses the case order. Linux perf counts user instructions separately, subtracting a shorter batch to remove startup and warmup.
* [Cycle runs](../../tools/scan_cycles.py) alternate command order. Counters include startup and one extra warmup compile per process. The five-way run times two compiles over ten passes per mode. The longer comparison times 12 compiles over 20 passes per mode.
* [Peak RSS](../../tools/scan_memory.py) is median Linux VmHWM across five fresh single-compile processes per mode on CPU 9, measured while blocked on output.

Run `python3 tools/scan_report.py` to check the stored counts and recompute ratios. For fresh measurements use GNU Make 4.3+, patch, Python 3.12+, Node, npm, Linux perf with user counters and a sibling sasso checkout containing the pinned revision or set `SASSO_DIR`. Choose available CPU IDs and run the benchmark commands serially.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j4 test-scan-units test-scan test-scan-spec test-scan-timed-spec
make test-scan-matrix
RUNTIME_PERF=1 make bench-scan BENCH_ARGS="--cpu 9 --rounds 5"
SCAN_CONFIRM=1 RUNTIME_PERF=1 make bench-scan BENCH_ARGS="--cpu 5 --rounds 5"
SCAN_PAIRED=1 RUNTIME_PERF=1 make bench-scan BENCH_ARGS="--cpu 9 --rounds 5"
SCAN_PAIRED=1 SCAN_CONFIRM=1 RUNTIME_PERF=1 make bench-scan BENCH_ARGS="--cpu 5 --rounds 5"
SCAN_CONTROL=1 RUNTIME_PERF=1 make bench-scan BENCH_ARGS="--cpu 9 --rounds 5"
SCAN_CONTROL=1 SCAN_CONFIRM=1 RUNTIME_PERF=1 make bench-scan BENCH_ARGS="--cpu 5 --rounds 5"
make bench-scan-cycles BENCH_ARGS="--cpu 9 --rounds 5"
SCAN_CONFIRM=1 make bench-scan-cycles BENCH_ARGS="--cpu 5 --rounds 5"
SCAN_LONG=1 make bench-scan-cycles BENCH_ARGS="--cpu 9 --rounds 10"
SCAN_LONG=1 SCAN_CONFIRM=1 make bench-scan-cycles BENCH_ARGS="--cpu 5 --rounds 10"
make bench-scan-memory BENCH_ARGS="--cpu 9 --rounds 5"
RUNTIME_PERF=1 make bench-scan-styles BENCH_ARGS="--cpu 9 --rounds 5"
SCAN_CONFIRM=1 RUNTIME_PERF=1 make bench-scan-styles BENCH_ARGS="--cpu 5 --rounds 5"
python3 tools/scan_report.py build
```

| Raw samples | CPU 9 | CPU 5 |
| --- | --- | --- |
| Experiment 35 | [main](scan.json) | [reverse](scan-confirm.json) |
| Same executable | [main](scan-paired.json) | [reverse](scan-paired-confirm.json) |
| Stock | [main](scan-control.json) | [reverse](scan-control-confirm.json) |
| Experiment 30 in both styles | [main](scan-styles.json) | [reverse](scan-styles-confirm.json) |
| Five-way | [main](scan-cycles.json) | [reverse](scan-cycles-confirm.json) |
| Long batches | [main](scan-cycles-long.json) | [reverse](scan-cycles-long-confirm.json) |
