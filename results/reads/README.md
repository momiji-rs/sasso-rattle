# Experiment 48 · How much does reading a Sass variable cost?

**Keep the cold slash path as the next experimental baseline.** This version used 0.48% fewer instructions on Bootstrap and 0.47% fewer on Bulma. It reduced median user cycles on both logical CPUs for both frameworks at both batch lengths. Adding direct string interpolation saved more instructions, but Bulma took longer in both long runs.

[Download the interactive comparison](reads.html) and open it locally. Select an input, CPU and batch length. The lower tables follow expression visits, variable reads and explicit clones by value type and compiler phase.

## What the evaluator does

The reference is the combined `names` compiler from [experiment 47](../coverage/README.md). A successful `read_site` lookup passes a reference into a callback. That callback can read a number, inspect a type or clone a value to return to Sass. Multiple reads can occur inside one expression. The [census](reads-counts.json) counts successful callbacks, including retries. It counts explicit `Value::clone` invocations separately from Rust moves and clones of individual fields.

| Baseline, expanded CSS | Bootstrap 5.3.8 | Bulma 1.0.4 |
| --- | ---: | ---: |
| Visits to `eval_expr_inner` | 156,554 | 134,407 |
| Binary expressions | 52,850 | 7,347 |
| Binary plans that returned a result | 36,295 | 3,251 |
| Binary expressions taking the general path | 16,555 | 4,096 |
| Successful variable read callbacks | 107,434 | 58,739 |
| Direct local slot / local search / table | 94,395 / 4,832 / 8,207 | 52,510 / 5,147 / 1,082 |
| Reads from numeric operations | 46,069 | 6,328 |
| Clones during ordinary variable expressions | 42,432 | 44,247 |
| Clones inside all read callbacks | 48,400 | 51,686 |
| Clones across the full compile | 89,833 | 190,549 |

The numeric path already borrows its operands. Optimizing every variable expression with an extra dispatch would repeat a [previously unsuccessful experiment](../arguments/README.md). These variants focus on what happens after a binding is found.

1. **Read binding** (`project`) uses [a borrowed projection](../../reads/value.rs) in ordinary expressions and two existing call shortcuts. A top-level slash number yields a clone of its quotient. Nested slash values in a list retain their spelling. Other values still use the normal clone. The callback accepts `FnOnce` because each successful lookup returns immediately.
2. **Cold path** (`cold`) adds a small inline test to `without_slash`. Only a slash value enters a separate function that consumes the box and discards the spelling. Ordinary values pass through. Bootstrap originally called the method 118,296 times, Bulma 115,661 times. Neither input passed an actual slash value to it. Projection alone reduced these calls to 71,503 and 65,444.
3. **Direct text** (`text`) also [borrows plain variable strings](../../reads/interpolation.rs) during interpolation. It appends the text to a buffer or shares the existing string handle for a lone interpolation. It checks the stack and reads the current scope on each use. Unresolved or non-string values return to the ordinary evaluator after releasing the frame borrow.

## What disappeared?

A [second observer](reads-sharing.json) distinguishes string appends from shared handles. Every successful shortcut removed one expression visit and one `Value::clone`. The handle path still performs an `Rc::clone` for the result. The counts cannot be interpreted as heap allocation savings.

| Input | Value clones before → direct text | Appended | Shared handle | Extra successful reads on fallback |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap | 89,833 → 85,173 | 3,029 | 1,631 | 797 |
| Bulma | 190,549 → 184,232 | 5,909 | 408 | 1,961 |
| Font Awesome 6.7.2 | 15,125 → 11,109 | 2,049 | 1,967 | 11 |
| Single interpolation | 2,048 → 0 | 0 | 2,048 | 0 |
| Mixed interpolation | 5,120 → 3,072 | 2,048 | 0 | 2,048 |

The [phase observer](reads-phases.json) attributes each baseline clone to the innermost marked phase. Its per-type totals equal those of the independent callback observer in both CSS styles. The two classifications overlap.

| Phase | Bootstrap clones | Bulma clones | Bulma string clones |
| --- | ---: | ---: | ---: |
| Expressions | 53,680 | 57,695 | 33,022 |
| Builtins | 11,194 | 59,331 | 44,535 |
| Statements | 20,509 | 17,231 | 5,262 |
| Mixin calls | 0 | 31,208 | 30,909 |
| Function calls | 1,607 | 23,758 | 22,289 |
| Function body | 2,715 | 1,326 | 663 |
| Argument collection | 128 | 0 | 0 |

A useful next experiment would attribute Bulma's 44,535 builtin string clones to individual operations and separate argument materialization from returned strings. On Bootstrap, 6,022 of the 16,555 general binary evaluations are short-circuit `and` or `or`. Any shortcut must preserve the returned Sass value and skip the same right operands.

## Complete compiles

Positive numbers below are percentages of user instructions saved against experiment 47. The two CPUs agree to the displayed precision. Each version includes the changes to its left.

| Short batches | Read binding | Cold path | Direct text |
| --- | ---: | ---: | ---: |
| Bootstrap | 0.32 | 0.48 | 0.78 |
| Bulma | 0.33 | 0.47 | 0.62 |
| Font Awesome | 0.15 | 0.21 | 1.50 |
| Large stylesheet | 0.53 | 0.58 | 0.71 |
| Outer writes | 0.56 | 2.33 | 2.33 |
| Single interpolation | 0.00 | −0.03 | 7.34 |
| Mixed interpolation | 0.64 | 0.81 | 2.54 |
| Expressions | 0.00 | 0.55 | 0.55 |
| Bootstrap compressed | 0.31 | 0.48 | 0.78 |
| Bulma compressed | 0.33 | 0.47 | 0.62 |

Ratios divide experiment 47 by the candidate within each paired pass and take the median. Higher than 1 favors the candidate. Pairs show logical CPUs 9 and 5. Both frameworks used three timed compiles per process in the [first](reads-time.json) and [reversed](reads-time-confirm.json) batches and twelve in the [long](reads-long.json) and [reversed long](reads-long-confirm.json) batches.

| Expanded workload | Cold cycles | Cold elapsed | Direct text cycles | Direct text elapsed |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap short | 1.043 / 1.027 | 1.015 / 1.037 | 1.034 / 1.052 | 1.014 / 1.044 |
| Bootstrap long | 1.051 / 1.017 | 1.061 / 1.032 | 1.100 / 0.998 | 1.126 / 0.977 |
| Bulma short | 1.050 / 1.068 | 1.062 / 1.082 | 0.994 / 1.056 | 1.001 / 1.034 |
| Bulma long | 1.007 / 1.040 | 0.983 / 1.051 | 0.996 / 0.945 | 0.955 / 0.972 |

[Stock sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a) used **2.48–2.50×** as many user cycles on Bootstrap and **4.76–5.08×** on Bulma as the cold build in the short batches. The machine was heavily loaded. The small instruction reductions repeated more closely than the cycle or elapsed ratios. These tests do not establish a general elapsed-time improvement.

## Measurement and correctness

Measured 2026-12-19 on a shared AMD Ryzen AI MAX+ 395 running x86-64 Linux with Rust 1.100.1. Timed drivers use the scoped allocator and `-O -Cpanic=abort -Ccodegen-units=1`. The [harness](../../tools/coverage_bench.py) alternates executable order across eight passes per input. CPU 5 reverses workload order. Each process reads the entry file once. Elapsed timing covers warmed compiles from parsing through emission, including imports. Perf user counters include startup and one warmup compile. The [clone probes](../../tools/reads_probe.py) run in separate executables.

* [Ordinary](reads-spec.json) and [timed](reads-timed-spec.json) builds compared 13,841 pinned UTF-8 SCSS inputs per variant and style against experiment 47's combined version. All three matched every result and diagnostic, including 10,724 successes and 3,117 errors per style. This preserves the [previous stack overflow differences](../coverage/README.md).
* All four drivers matched stock CSS and stderr across 185 inputs in both styles. The Dart Sass 1.104.1 CSS check retains the existing adjustments for Bootstrap's compressed banner and an empty custom property. The [mapping checks](reads-maps.json) matched CSS and VLQ mappings on seven files and verified the late missing-target error.
* Each variant passed 262 unit tests with one ignored. The [binding fixture](../../reads/bindings.scss) covers shadowing, Unicode, non-string fallbacks and slash spelling. Its two top-level slash reads exercise the conversion that the framework inputs did not trigger.

## Reproduce

Use `python3 tools/reads_report.py` for offline validation and an in-memory replay of the interactive report. Fresh data requires GNU Make 4.3+, patch, Python 3.12+, Rust 1.100.1, Node, npm, Linux perf with user counters and a sibling sasso checkout containing the pin or `SASSO_DIR`. Use two available CPUs and run the benchmarks serially.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j8 test-reads test-reads-units test-reads-maps test-reads-sharing test-reads-phases
make test-reads-spec
make test-reads-timed-spec
make bench-reads BENCH_ARGS="--cpu 9 --rounds 4"
READS_CONFIRM=1 make bench-reads BENCH_ARGS="--cpu 5 --rounds 4"
READS_LONG=1 make bench-reads BENCH_ARGS="--cpu 9 --rounds 4"
READS_LONG=1 READS_CONFIRM=1 make bench-reads BENCH_ARGS="--cpu 5 --rounds 4"
python3 tools/reads_report.py build --write
```
