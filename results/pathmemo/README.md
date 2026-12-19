# Experiment 30 · Caching numeric results on paths without side effects

Bulma made **1,674 calls to `bulmaStringToNumber` and executed its body only 21 times**. A cache of up to 32 results per closure reached the ceiling predicted by [experiment 29](../plans/README.md). Full Bulma compiles executed **11.52% fewer user instructions** and ran **1.07–1.21×** faster than experiment 29. A single cached result produced just 27 hits and cost 4.82% more instructions.

## How far from 10×?

The cumulative comparison measures [stock sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a), experiment 29 and this Rust prototype in the same run with matched compiler settings. Each ratio divides the reference median by the candidate median. Pairs show CPU 9 / CPU 5. A value above one favors the candidate.

| Expanded input | Wall vs stock | User cycles vs stock | Instructions vs stock | User cycles vs exp. 29 |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap 5.3.8 | 1.991 / 1.925 | 2.102 / 2.023 | 2.763 / 2.763 | 0.983 / 1.020 |
| Bulma 1.0.4 | **4.067 / 4.445** | **3.955 / 4.297** | 4.576 / 4.576 | 1.125 / 1.130 |
| Font Awesome 6.7.2 | 1.079 / 0.971 | 1.068 / 0.989 | 1.034 / 1.034 | 1.025 / 0.964 |
| Large stylesheet | 1.097 / 1.062 | 1.097 / 1.075 | 1.084 / 1.084 | 0.980 / 0.975 |

None of these inputs reached 10×. Reaching that goal on Bulma would require cutting roughly another 56–59% of current wall time at the observed ratios. Bootstrap would need about 80%. Caching this one conversion accounts for only part of the cumulative result.

## Why checking the executed path matters

Bulma's converter has a branch that calls `log` and another that calls `to-length`. Neither executes for the 21 quoted decimal strings observed here. A whole-body rule that rejects all unknown calls would exclude the converter.

The [cache](../../pathmemo/cache.rs) is attached to a captured function and lives for one compile. [Integration points](../../tools/pathmemo_source.py) come after argument evaluation and the existing shortcuts. The key includes the exact string bytes and quote state. Eligible calls take one positional string of at most 64 bytes with no other arguments, defaults or rest parameter. The closure may only capture the global scope. Source maps, host functions, plain CSS and supports declarations bypass the experiment.

On a miss, the normal evaluator checks each reached statement before running it. Conditions and loop bounds must pass. Branch bodies are checked only when entered. Inside expressions, even lazy operands must pass. Variable reads must resolve in the invocation's local scopes. The allowed calls are legacy `if()` and a short list of deterministic operations in the actual `sass:string`, `sass:map`, `sass:list` and `sass:meta` modules. A user module with the same namespace fails the check.

Global writes, external reads, unknown calls, warnings, deprecations and unsupported operations disqualify the invocation. Only a successful unitless numeric result can enter the table. A full table still serves hits and skips validation on new keys. The single-entry variant replaces its value on the next eligible store. Neither variant caches errors.

## Separate comparisons against experiment 29

The following paired tests isolate this experiment. The instruction column reports the 32-entry candidate against experiment 29. The last column shows what happens when only the last eligible result is retained.

| Input | Hits / attempts with 32 entries | Instruction change | Wall ratio with 32 | Wall ratio with one |
| --- | ---: | ---: | ---: | ---: |
| Bulma | 1,653 / 1,674 | −11.519% | 1.210 / 1.074 | 0.906 / 1.024 |
| Bootstrap | 0 / 114 | +0.057% | 0.985 / 1.068 | 0.842 / 0.982 |
| One repeated string | 1,023 / 1,024 | −94.327% | 20.194 / 20.252 | 20.238 / 19.366 |
| Cycle of 21 | 1,003 / 1,024 | −91.053% | 12.675 / 10.825 | 0.752 / 0.831 |
| Cycle of 33 | 961 / 1,024 | −87.203% | 9.308 / 8.317 | 0.831 / 0.784 |
| Unique strings | 0 / 1,024 | +1.091% | 0.932 / 0.983 | 0.832 / 0.815 |
| Changing global | 0 / 1,024 | +10.047% | 0.811 / 0.961 | — |

The four [string workloads](../../pathmemo/fold.scss) repeatedly scan characters and look up scores. They show how much work can disappear when a costly loop sees repeated inputs. Their speedups describe deliberately concentrated workloads. With 33 rotating inputs, 31 calls bypassed the full table. With unique inputs, 992 did. The single-entry variant rechecked every unique string and used 25.81% more instructions than experiment 29.

Disabling caching in the new binary cost about 0.04% extra instructions on Bulma. Enabling it in that same binary saved 11.55%. Bootstrap rejected every candidate. Font Awesome and the large stylesheet had no candidates. Timings on the shared host fluctuated even for these controls.

The [changing-global workload](../../pathmemo/changing.scss) paid to reject the same function on every call. A follow-up could record why a call failed and skip future validation at unconditional external reads. Rejecting a whole function after a single impure branch would also lose safe opportunities on other inputs.

## Checks

* The three modes matched experiment 29 and stock sasso CSS and driver stderr on 131 inputs in both styles. The [Dart Sass 1.104.1 comparison](../../tools/storage_bench.py) retains the two inherited adjustments for the compressed Bootstrap banner and one empty custom property in `output_guards`.
* [Guards](../../pathmemo/guards.scss) cover quote state, redefinition, writes, reads, warnings, recursion, named and defaulted arguments, units, long inputs and a lazy external read. A [shadowed namespace](../../pathmemo/shadow.scss) calls a stateful user function. A [late error](../../pathmemo/error.scss) after a repeat matched the previous Rust diagnostic and Dart Sass message, line and column. [Rust tests](../../pathmemo/checks.rs) also compare warning order and source maps.
* [Ordinary optimization](pathmemo-spec.json) and [timed flags](pathmemo-timed-spec.json) each matched experiment 29 on 13,841 SCSS cases per style and mode, including 10,724 successful compiles and 3,117 errors. These comparisons measure regressions relative to that build.

## Reproduce

Measured 2026-12-19 on a shared AMD Ryzen AI MAX+ 395, x86-64 Linux with Rust 1.100.1. The drivers use the scoped allocator and `-O -Cpanic=abort -Ccodegen-units=1`. Each process reads the entry once, then each compile repeats parsing, imports, evaluation and expanded emission with fresh caches.

[Paired tests](../../tools/pathmemo_bench.py) use five ABBA rounds, ten warmed samples per side and separate perf instruction counts with the shorter batch subtracted. [Three-way tests](../../tools/pathmemo_stock.py) alternate engine order over eight samples per engine. Equal batch sizes include one untimed warmup in process-wide perf counts. Wall time excludes the warmup. CPU 5 reverses workload order and the three-way test's starting engine order.

Run `python3 tools/pathmemo_report.py` to verify the published captures. Rebuilding needs GNU Make 4.3+, patch, Python 3.12+, Node, npm, Linux perf user counters and a sibling sasso checkout containing the pin or `SASSO_DIR`. Choose available CPUs and run benchmark commands serially.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j4 test-pathmemo-units test-pathmemo test-pathmemo-spec test-pathmemo-timed-spec
RUNTIME_PERF=1 make bench-pathmemo BENCH_ARGS="--cpu 9 --rounds 5"
PATHMEMO_CONFIRM=1 RUNTIME_PERF=1 make bench-pathmemo BENCH_ARGS="--cpu 5 --rounds 5"
make bench-pathmemo-stock BENCH_ARGS="--cpu 9 --rounds 4"
PATHMEMO_CONFIRM=1 make bench-pathmemo-stock BENCH_ARGS="--cpu 5 --rounds 4"
python3 tools/pathmemo_report.py build
```

[Paired 9](pathmemo.json) · [Paired 5](pathmemo-confirm.json) · [Three-way 9](pathmemo-stock.json) · [Three-way 5](pathmemo-stock-confirm.json) · [Counters and error checks](pathmemo-counts.json)
