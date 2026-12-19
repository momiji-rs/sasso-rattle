# Experiment 31 · When can a cached function read globals?

A string loop with a stable global ran around **20× faster** than [experiment 30](../pathmemo/README.md). Changing the global once every 64 calls still gave about **9×**. Bootstrap and Bulma gained **zero new hits**. I would keep the previous compiler as the framework baseline. This experiment shows when the extra bookkeeping pays for itself.

## The mechanism

The [generator](../../tools/dependencies_source.py) starts from the previous 32-entry cache. It keeps the one-string argument filter, unitless numeric result requirement and checks on executed statements. Calls that write globals, warn or invoke unknown functions remain ineligible. [Four policies](../../dependencies/policy.rs) run in one candidate executable.

| Mode | Global reads | Behavior on repeated failures |
| --- | --- | --- |
| `base` | Reject | Keep checking |
| `watch` | Validate captured values | Keep checking |
| `backoff` | Reject | Pause new entries |
| `both` | Validate captured values | Pause new entries |

Each argument key records up to four distinct globals in the **defining closure's own global frame**. The compiler checks the current value of every recorded name before returning a result. It compares unitless numbers by all 64 bits, strings by bytes and quote state, booleans by value and null by type. A mismatch evicts the old result before any capacity or pause decision. Variable names and string values are limited to 64 bytes. Collections, unit-bearing globals, namespaced expressions and reads that require resolving a star import remain unsupported.

Reads are collected while checking expressions on the actual path. A condition can itself depend on a global, so the condition is checked before choosing the branch. The check conservatively visits lazy operands. Calling an imported function still uses that function's lexical frame. Changing the caller's same-named variable cannot invalidate its cache.

The adaptive policy counts invalidated entries and failed stores per closure. A successful hit resets the count. Four events start a pause covering 32 eligible misses, including the triggering lookup when an invalidation starts the pause. A rejected replacement after an invalidation can contribute a second event. During a pause, valid cached keys remain usable and the interpreter executes misses without checking their bodies for reuse. These thresholds were chosen for the experiment.

## Measurements

The [workload generator](../../tools/dependencies_bench.py) seeds the [character scoring loop](../../pathmemo/fold.scss) from a global variable. Each input makes 1,024 calls with the same string. The previous compiler rejected the first read of that global on every call.

| Global value | Hits with both | Invalidations with both | Watch alone, instructions | Both, instructions | Both, wall ratio |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fixed | 1,023 | 0 | −94.057% | −94.057% | 19.662 / 21.804 |
| Updated every 64 calls | 1,007 | 16 | −90.616% | −90.616% | 9.641 / 9.014 |
| Updated on every call | 0 | 116 | +27.167% | +1.926% | 0.874 / 0.863 |

Wall ratios divide the experiment 30 median by the candidate median, in CPU 9 / CPU 5 order. Instruction changes use CPU 9. The other run agreed within 0.003 percentage points. Negative percentages mean less work. With constant changes, tracking alone invalidated 1,023 entries. Backoff skipped 908 attempts to record dependencies. The remaining overhead still slowed both runs.

### Does the policy recover the previous penalty?

The [short global read](../../pathmemo/changing.scss) from experiment 30 has less work to amortize a lookup. With both features active, it used 4.267% fewer instructions than experiment 30 and ran 1.146× / 1.063× faster. Tracking alone added 17.646% more instructions. Backoff alone removed 6.073%.

A direct control against [experiment 29](../plans/README.md), before string memoization, measured **5.351% more instructions with both** and **3.364% more with backoff alone** on that same input. The new policy recovered only part of the original penalty. On the longer loop with constant changes, both features together still cost 3.626% more instructions than experiment 29.

### Frameworks and controls

| Input | Both, instruction change vs experiment 30 | Both, wall ratio | Observation |
| --- | ---: | ---: | --- |
| Bootstrap 5.3.8 | −0.003% | 1.049 / 1.050 | 22 rejected, 92 bypassed, zero hits |
| Bulma 1.0.4 | +0.032% | 1.090 / 0.955 | Same 1,653 hits as before |
| Font Awesome 6.7.2 | +0.001% | 0.953 / 0.985 | No candidates |
| Large stylesheet | −0.001% | 0.941 / 0.787 | No candidates |
| 21 rotating strings | +0.651% | 0.990 / 0.995 | Same 1,003 hits as before |

Wall ratios moved even on inputs with no eligible calls. Bootstrap's apparent gain cannot be confidently attributed to saved evaluation. The two real frameworks together provide little evidence for enabling the new policy by default. The clearest win requires a repeated, expensive function that reads stable globals.

## Behavioral checks

* [Switching dependencies](../../dependencies/guards.scss) exercises side effects in argument evaluation, changes to branch conditions, a formerly safe path that starts warning, a small numeric change amplified by multiplication, quote changes and the four-name limit. [Lexical scope](../../dependencies/lexical.scss) recorded three hits and one invalidation after an actual module assignment. The [late error](../../dependencies/error.scss) matched the previous diagnostic and Dart Sass 1.104.1's message and location.
* In [mixed traffic](../../dependencies/mixed.scss), eight reads of the safe key hit while 56 calls to the mutating path bypassed validation. All 64 mutations still executed. When [values stabilized](../../dependencies/recover.scss) after 12 calls, tracking alone hit 116 times in 128 calls. The combined policy hit 91 times, losing 25 opportunities while waiting to retry.
* All four policies matched experiment 30 and stock sasso CSS and driver stderr on 138 inputs in expanded and compressed styles. The comparison to Dart Sass 1.104.1 keeps the [existing adjustments](../../tools/storage_bench.py) for Bootstrap's compressed banner and one empty custom property in `output_guards`. [Unit tests](../../dependencies/checks.rs) compare warnings and source maps. The cache stays disabled when source maps are requested.
* Compared with experiment 30, [timed flags](dependencies-timed-spec.json) matched on 13,841 SCSS inputs per style and mode, comprising 10,724 successes and 3,117 errors. With [ordinary optimization](dependencies-spec.json), the stack byte guard reported Stack Overflow at column 685 instead of 676 on issue 221260 and 712 instead of 703 on issue 221264. The shifts occurred in both styles and all four modes, including the control with both features off. The 16 observations involve two inputs that already differ from [Dart Sass](dependencies-overflow.json). The spec report calls the previous executable `base` and the new executable's disabled mode `control`.

## Reproduce

Measured 2026-12-19 on a shared AMD Ryzen AI MAX+ 395, x86-64 Linux with Rust 1.100.1. The timed Rust executables use the scoped allocator and `-O -Cpanic=abort -Ccodegen-units=1`. Each process reads the entry file once. Each full compile parses, imports, evaluates and emits expanded CSS with fresh caches. Five calibrated ABBA rounds yield ten warmed samples per side. CPU 5 reverses the comparison order. Linux perf counts user instructions in separate batches, subtracting a shorter batch to remove startup and warmup costs.

Use `python3 tools/dependencies_report.py` to verify the published data. Fresh captures require GNU Make 4.3+, patch, Python 3.12+, Node, npm, Linux perf user counters and a sibling sasso checkout containing the pinned revision or `SASSO_DIR`. Choose available CPU IDs and run the benchmark commands serially.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j4 test-dependencies-units test-dependencies test-dependencies-spec test-dependencies-timed-spec
RUNTIME_PERF=1 make bench-dependencies BENCH_ARGS="--cpu 9 --rounds 5"
DEPENDENCIES_CONFIRM=1 RUNTIME_PERF=1 make bench-dependencies BENCH_ARGS="--cpu 5 --rounds 5"
DEPENDENCIES_CONTROL=1 RUNTIME_PERF=1 make bench-dependencies BENCH_ARGS="--cpu 9 --rounds 5"
DEPENDENCIES_CONTROL=1 DEPENDENCIES_CONFIRM=1 RUNTIME_PERF=1 make bench-dependencies BENCH_ARGS="--cpu 5 --rounds 5"
python3 tools/dependencies_report.py build
```

[CPU 9](dependencies.json) · [CPU 5](dependencies-confirm.json) · [Control 9](dependencies-control.json) · [Control 5](dependencies-control-confirm.json) · [Counters](dependencies-counts.json) · [Workloads](../../tools/dependencies_bench.py)
