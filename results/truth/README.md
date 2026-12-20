# Experiment 53 · When does Sass need the value?

**All 6,022 logical operations observed in Bootstrap 5.3.8 can run as truth tests.** The first implementation found only 3,987. Following parentheses exposed the other 2,035. In every build, 3,196 operations skipped the right operand and 2,826 evaluated it.

[Download the interactive comparison](truth.html) and open it locally. Choose Joined to compare the full changes. Choose Predicate to isolate grouping or Group to isolate copying in expressions that return values.

## Why parentheses mattered

An expression such as `$name or "default"` can return a string, list or map. An `@if` around the same expression only needs to know whether the selected value is truthy. A parenthesized expression normally produces an owned value and strips a top-level slash spelling. Both a slash and its numeric quotient are truthy. This makes it safe to carry a truth test through the parentheses.

The [source builder](../../tools/truth_source.py) changes condition evaluation in statements, function bodies, the utility loop, legacy and modern `if()` and unary `not`. The [Rust implementation](../../truth/eval.rs) checks the stack at recursive steps. Expressions that can interpolate text or invoke functions go through the existing evaluator. A variable missing from the lexical scopes still goes through star module lookup and diagnostic rendering.

| Build | Change | Bootstrap logical operations handled as tests | Borrowed variable tests |
| --- | --- | ---: | ---: |
| [Joined](../chains/README.md) | Experiment 52 with caller slot restoration disabled | 0 | 0 |
| Predicate | Test variables, plain literals, negation and short circuits directly | 3,987 | 6,693 |
| Group | Also pass the test through parentheses | 6,022 | 6,723 |
| Select | Also borrow a bare left variable in a value context | 6,022 | 6,723 |

Select copies the left value only if the operator returns it. When the right side runs, the borrow has already ended. The right side can call a function and update the same binding. Operators with a complex left side use ordinary evaluation.

## Where the work went

| Expanded input | Owned evaluations, Joined → Group | Whole-value clones, Joined → Group | Clones with Select |
| --- | ---: | ---: | ---: |
| Bootstrap 5.3.8 | 156,554 → 133,315 | 89,833 → 83,110 | 83,110 |
| Bulma 1.0.4 | 132,898 → 126,474 | 112,082 → 109,360 | 109,360 |
| [Nested conditions](../../truth/conditions.scss) | 40,968 → 4,104 | 16,385 → 1 | 1 |
| [Value selection](../../truth/selection.scss) | 36,877 → 36,877 | 16,385 → 16,385 | 8,193 |

The [separate counters](truth-counts.json) count entries to `eval_expr` as owned evaluations. A direct test still visits its expression. For example, Group visited 10,284 parenthesized tests on Bootstrap. The 23,239 fewer owned evaluations include those visits, 6,022 logical operations, 210 negations and 6,723 variable tests.

The avoided Bootstrap clones break down into 2,939 nulls, 1,980 booleans, 1,124 numbers, 629 strings and 51 maps. All seven measured inputs in both styles retained identical allocation counts and requested bytes. On the selection loop, Select skipped 4,096 list clones and 4,096 map clones. Both frameworks made zero use of that additional shortcut.

## Complete compile time

Speedups are medians of paired reference time divided by candidate time on logical CPU 9 and CPU 5, respectively. Values above 1× favor the candidate. The first three rows compare Group to Joined. The last row isolates Select's additional change.

| Expanded workload | Short batch instructions saved | Short elapsed | Long elapsed |
| --- | ---: | ---: | ---: |
| Bootstrap | −0.028% | 1.019× / 0.930× | 1.009× / 0.970× |
| Bulma | 0.073% | 1.063× / 0.882× | 0.980× / 1.014× |
| Nested conditions | 20.655% | 1.553× / 1.229× | 1.343× / 1.370× |
| Value selection, Select vs Group | 10.935% | 1.124× / 1.202× | 1.166× / 1.174× |

**Keep Joined as the framework baseline.** Each loop repeats the targeted operation 4,096 times and improved on both CPUs. The framework gains did not repeat. For perspective, short expanded Group runs against stock sasso 0.23.3 reached 2.68× / 2.22× on Bootstrap and 5.31× / 4.60× on Bulma. These ratios include all the earlier work and remain below 10×.

## Which conditions still require the ordinary evaluator?

The [additional observer](../../tools/truth_plans.py) marks only a binary expression passed straight from a Group truth test into the ordinary evaluator. It records the actual outcome of the existing binary shortcut. Descendants receive their own context.

| Expanded input | Existing shortcut returned a result | General binary evaluation |
| --- | ---: | ---: |
| Bootstrap | 17,934 | 4,927 |
| Bulma | 2,292 | 1,053 |
| Font Awesome | 784 | 17 |

These [counts](truth-plans.json) explain why many tests still pay for a trip through the value evaluator. Bootstrap already has a shortcut for 78.45% of the 22,861 direct binary tests, including 8,326 greater-than-or-equal comparisons between variables. The next experiment should measure returning a boolean directly from existing comparison plans. A failed shortcut must still evaluate each operand exactly once. Of the 4,927 general cases, 2,061 compare a variable for equality with a string template. Profile those templates separately before changing interpolation.

## Checks and method

* [Ordinary](truth-spec.json) and [timed](truth-timed-spec.json) builds of all three candidates matched Joined on 13,841 pinned UTF-8 SCSS inputs per style, covering 10,724 successes and 3,117 errors. Existing [deep recursion differences against Dart Sass](truth-overflow.json) remain. Each candidate passed 262 unit tests with one ignored.
* All four evaluators matched stock CSS and stderr on 201 inputs in both styles. The Dart Sass 1.104.1 CSS comparison retains the earlier adjustments for Bootstrap's compressed banner and an empty custom property. The [source map comparison](truth-maps.json) checked CSS and VLQ mappings for seven files plus a late missing-target error.
* A [12 by 12 matrix](../../tools/truth_matrix.py) checks returned values, side effects and nested conditions. The right side also mutates its left binding in a separate check. Seven [error cases](truth-matrix.json) check the message, line and column against Dart Sass in both styles. The [semantic fixture](../../truth/logic.scss) includes skipped errors, star imports, slash values, both forms of `if()`, and calls that update a global counter.
* The [observer](../../tools/truth_probe.py) records each evaluated logical operator once. Index 0 means the left value won, 1 means the right ran, and 2 records the shape of that evaluated right operand. Operator counts and operand shapes are separate views of the same events. [Replay](../../tools/truth_report.py) reconciles them across builds. These counts exclude operations bypassed by earlier specializations.
* Timing uses eight paired passes per CPU and batch length with alternating driver order. CPU 5 reverses workload and starting driver order. Short and long batches compile Bootstrap and Bulma 3 and 12 times, and the two loops 10 and 30 times. Elapsed time includes warm parsing, imports, evaluation and emission. Perf user instructions and cycles include startup and one warmup. Allocation and clone counts come from separate executables.

## Reproduce

Run `python3 tools/truth_report.py` to validate the captures and replay the offline report. Fresh runs require GNU Make 4.3+, patch, Python 3.12+, Rust 1.100.1, Node, npm, Linux perf with user counters and a sibling sasso checkout containing the pinned commit or `SASSO_DIR`. Run benchmarks serially on two available CPUs.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j8 test-truth test-truth-units test-truth-maps test-truth-matrix test-truth-plans
make test-truth-spec
make test-truth-timed-spec
make bench-truth BENCH_ARGS="--cpu 9 --rounds 4"
TRUTH_CONFIRM=1 make bench-truth BENCH_ARGS="--cpu 5 --rounds 4"
TRUTH_LONG=1 make bench-truth BENCH_ARGS="--cpu 9 --rounds 4"
TRUTH_LONG=1 TRUTH_CONFIRM=1 make bench-truth BENCH_ARGS="--cpu 5 --rounds 4"
python3 tools/truth_report.py build --write
```
