# Experiment 25 · Can the parser choose the fast path?

The [classifier](../../dispatch/plan.rs) records which fast path could apply when it builds a binary expression. For legacy `if` calls it marks the first argument when the condition and selected map lookup use the same variable and literal key. The [generator](../../tools/dispatch_source.py) starts from [experiment 24](../fusion/README.md), a private copy of [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). Both prototypes keep the original tree for diagnostics and fallback.

- **Filter** skips the numeric and fusion matchers at ordinary binary sites. Candidates still go through the previous runtime matcher.
- **Direct** uses the tag to select a [single operation](../../dispatch/execute.rs). It can skip name and positional checks already established by the parser. Both variants recheck actual values, module ownership, shadowing, host functions and lazy branch semantics where relevant. An ineligible call falls back to ordinary evaluation.

## Full compilation

Direct selection cut **0.69%** of Bootstrap's user instructions and **0.11%** of Bulma's. Bootstrap and Bulma both ran faster on CPU 9 and slower on CPU 5. The data does not establish a reliable framework speedup. I would keep this as an experiment.

Both variants are separate executables compared with `fusion-run all`. Instruction deltas use CPU 9 per compile, with negative values for less work. Wall speedups are the previous median divided by the new median.

| Input | Filter instructions | Direct instructions | Filter wall 9 / 5 | Direct wall 9 / 5 |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap 5.3.8 | −0.43% | −0.69% | 0.96× / 0.97× | 1.09× / 0.98× |
| Bulma 1.0.4 | −0.07% | −0.11% | 0.91× / 1.01× | 1.20× / 0.99× |
| Font Awesome 6.7.2 | −0.02% | +0.01% | 0.91× / 1.02× | 1.14× / 1.04× |
| `large` | ≈0% | ≈0% | 0.89× / 1.07× | 1.06× / 0.95× |
| `outer_write` | −2.51% | −1.59% | 0.97× / 1.02× | 1.00× / 1.05× |
| `pair` | −1.00% | −5.70% | 1.00× / 1.12× | 1.16× / 0.89× |
| `miss` | −14.76% | −14.81% | 1.10× / 1.07× | 1.13× / 1.03× |
| `variable_units` | ≈0% | −1.09% | 1.03× / 0.92× | 1.01× / 0.92× |
| `cold` | +0.53% | +0.75% | 1.08× / 1.14× | 0.99× / 0.95× |

The clearest win was rejecting an impossible match. In `miss`, the parser sees the unit in `$x + 2px` once and skips both matchers 4,096 times. In `variable_units`, `$y` holds the same `2px` but the evaluator must check it at runtime. The `cold` file has 3,072 binary sites, each executed once. It pays for classification with no repeated visits to amortize that cost.

Measured 2026-12-19 on a heavily loaded shared AMD Ryzen AI MAX+ 395 running Linux x86-64 with Rust 1.100.1. The [harness](../../tools/dispatch_bench.py) uses four calibrated ABBA rounds per comparison, eight warmed in-process samples per side. CPU 5 reverses all 33 comparisons. The drivers read the entry file once per process, then parse, evaluate, import and emit expanded CSS afresh. Linux perf samples `instructions:u` separately, subtracting a shorter batch to remove fixed overhead. Instruction deltas agreed within 0.01 percentage points. Even `large`, with zero binary visits, varied widely in elapsed time. No percentage here should be compounded with earlier experiments.

## Parse and storage cost

The [replay harness](../../tools/dispatch_replay.py) captures every input to `parse_inner` during an untimed compile, including imports, repeated parses and syntax flags. Each [replay](../../dispatch/replay.rs) parses and drops the trees in order inside one fresh arena scope. The two builds agree on input count, source bytes, input digest and total top-level statements. Replay excludes filesystem access, evaluation and output. The comparison uses the common parser change in the direct build.

| Input | Parse calls | Source bytes | Parser bytes requested in both | Parse instructions | Parse wall 9 / 5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bootstrap | 87 | 325,626 | 2,633,218 | +0.10% | 0.96× / 1.06× |
| Bulma | 73 | 289,147 | 2,820,327 | +0.06% | 0.93× / 1.06× |
| Font Awesome | 14 | 180,427 | 2,106,586 | +0.01% | 0.98× / 0.97× |
| `large` | 1 | 9,303 | 148,288 | +0.01% | 1.01× / 0.95× |
| `cold` | 1 | 33,816 | 1,316,167 | +1.16% | 0.91× / 0.94× |

On this x86-64 build, `Expr` stayed at 32 bytes and `CallArg` at 64. The tags fit in existing padding. The [allocation meter](../../tools/storage_meter.py) recorded identical allocation counts and requested bytes for the parser and the full compile on all 17 observed inputs. These are allocator requests, not peak RSS. Layout can vary by target and compiler.

## What still reaches the evaluator?

The [audit builds](../../tools/dispatch_audit.py) count the binary expressions that actually reach the evaluator. The original and direct builds had identical visit totals and successful numeric and fusion counts on all 17 inputs. Each binary visit tagged ordinary skips both runtime matchers. A numeric candidate has the right syntax, but still needs two unitless numbers. The observer inspects the values produced on the ordinary path after a miss, without reading a variable twice for profiling.

| Input | Binary visits | Ordinary | Numeric candidates | Unitless hits | Numeric misses |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bootstrap | 59,889 | 18,415 | 31,243 | 12,511 | 18,732 |
| Bulma | 53,825 | 8,947 | 12,258 | 12,022 | 236 |
| Font Awesome | 1,587 | 473 | 766 | 735 | 31 |
| `outer_write` | 8,192 | 4,096 | 4,096 | 4,096 | 0 |

The remaining binary visits are candidates for the other fused operations. Legacy `if` visits are calls, so the table excludes them.

On Bootstrap, **15,731 of 18,732 misses (83.98%)** were comparisons or subtractions between two values with the same single unit.

| Unit | Greater than or equal | Subtraction |
| --- | ---: | ---: |
| `rem` | 6,968 | 6,354 |
| `px` | 1,209 | 1,200 |

The [existing coercion routine](https://github.com/momiji-rs/sasso/blob/e7d331a41739d2db008e5f58fa3f92bb03ccae2a/core/src/eval/binop.rs) already avoids conversion for identical units. The next experiment could read both numbers once and compare their values directly, or retain the left unit for subtraction. A same-unit check must run on every visit. Distinct units, compound units and non-numbers still require the general path. Bulma had only 236 numeric misses in total, so this opportunity appears specific to some workloads.

## Checks and reproduction

- The two drivers agreed with experiment 24 on CSS and stderr for 103 inputs in both styles plus a [late error](../../fusion/late-error.scss). The harness checks the previous driver against stock and stock CSS against Dart Sass 1.104.1 with [two existing adjustments](../../tools/storage_bench.py) for the compressed Bootstrap banner and a missing empty custom property in `output_guards`.
- The [new tests](../../dispatch/checks.rs) inspect tags directly. A [changing-input mixin](../../dispatch/changing.scss) exercises unitless and dimensioned values at the same sites. The direct build passed 240 unit tests with one ignored.
- Both variants matched experiment 24 across 13,841 SCSS inputs per style with [benchmark flags](dispatch-timed-spec.json). Each style had 10,724 successes and 3,117 errors. The [ordinary optimized build](dispatch-spec.json) shifted the stack overflow positions on the same four malformed inputs seen in experiment 24. Four cases, two variants and two styles account for 16 records. Their [Dart Sass errors](dispatch-overflow.json) already differed from the Rust reference. No CSS, status or stderr differences were observed.

Run `python3 tools/dispatch_report.py` to check the published captures. For fresh measurements use GNU Make 4.3+, patch, Python 3.12+, Rust 1.100.1, Node, npm, Linux perf with user instruction counters and a sibling sasso checkout containing the pin, or set `SASSO_DIR`. Choose available CPU IDs. Run the benchmarks serially.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j3 build/dispatch-direct-run build/dispatch-filter-run build/fusion-run
make -j3 test-dispatch-spec test-dispatch-timed-spec test-dispatch-units
make -j3 test-dispatch
RUNTIME_PERF=1 make bench-dispatch BENCH_ARGS="--cpu 9 --rounds 4"
DISPATCH_CONFIRM=1 RUNTIME_PERF=1 make bench-dispatch BENCH_ARGS="--cpu 5 --rounds 4"
python3 tools/dispatch_report.py build
```

[CPU 9](dispatch.json) · [CPU 5](dispatch-confirm.json) · [Visit counts and allocation data](dispatch-counts.json)
