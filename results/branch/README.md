# Experiment 54 · How much can a direct comparison save?

**Keep Joined as the framework baseline.** The combined evaluator used 1.285% fewer instructions on Bootstrap, yet took longer in both long runs. Nested comparisons sped up by 1.43–1.47× and empty string tests by 1.20–1.21× in those runs.

[Download the interactive comparison](branch.html) and open it locally. Choose Group as the reference for Direct, then Direct as the reference for Jump. Compare Literal with Joined to isolate the empty string change.

## What were the 2,061 templates?

[Experiment 53](../truth/README.md) recorded 2,061 general equality tests in Bootstrap 5.3.8 with a variable on the left and a string template on the right. The [syntax observer](../../branch/inspect.rs) classified the pieces of each template without evaluating it again. Every one was a quoted empty string. The parser represents that case with an empty sequence of pieces. The earlier shortcut accepted only a single literal piece.

| Framework | Variable | Equal to an empty string | Unequal to an empty string |
| --- | --- | ---: | ---: |
| Bootstrap | `$property-class` | 1,623 | 0 |
| Bootstrap | `$infix` | 438 | 6 |
| Bulma 1.0.4 | `$target` | 49 | 0 |

[Both output styles](branch-inspect.json) produced the same counts. The new rule requires a quoted template with zero pieces, a variable on the left, and equality or inequality. A template containing interpolation can run code even when its result is empty. The [side effect test](../../branch/effects.scss) checks that this still happens.

## Six builds

| Build | Starting point | Change |
| --- | --- | --- |
| Joined | [Experiment 52](../chains/README.md) | Map reuse and borrowed arguments with caller slot restoration off |
| Literal | Joined | Recognize a quoted empty string and inspect the current variable binding |
| Group | [Experiment 53](../truth/README.md) | Direct truth tests through parentheses |
| Direct | Group | Return a Rust boolean directly from successful comparison plans |
| Jump | Direct | Loop through parentheses and jump to the right operand when needed |
| Both | Jump | Enable Literal as well |

[Direct](../../branch/compare.rs) uses the same unit restrictions as the numeric evaluator. The [builder](../../tools/branch_source.py) shares the guards for literal equality, type checks, map predicates and channel comparisons with the value evaluator. If a plan fails, the evaluator runs the two operands once in source order and applies the ordinary Sass operator. The [Jump loop](../../branch/jump.rs) tests the left side recursively. It can then return immediately or continue at the right side without keeping a pending call for that operand. Expressions that need to return a Sass value still use the ordinary short-circuit rules.

## What changed during a full compile?

| Expanded Bootstrap | Ordinary evaluations | Whole-value clones | General comparisons in truth tests |
| --- | ---: | ---: | ---: |
| Joined | 156,554 | 89,833 | — |
| Literal | 152,420 | 87,766 | — |
| Group | 133,315 | 83,110 | 4,927 |
| Direct | 110,454 | 83,110 | 4,927 |
| Jump | 110,454 | 83,110 | 4,927 |
| Both | 106,320 | 81,043 | 2,860 |

[Untimed counters](branch-counts.json) measure calls to `eval_expr` and explicit `Value::clone` operations. A direct test still has work to do. Bypassing 32.09% of ordinary evaluations and 9.78% of clones on Bootstrap therefore translates into much smaller instruction savings. In Bulma, ordinary evaluations fell from 132,898 to 123,031 and clones from 112,082 to 109,311.

The [previous comparison census](../truth/truth-plans.json) gives the Group column for general comparisons. Direct and Jump answered 9,883 numeric and 8,051 other comparisons with a shortcut. Both added 2,067 empty string hits, reducing general comparisons by 41.95%. Bootstrap skipped 3,196 right operands and evaluated 2,826, matching the earlier census.

## Full compilation costs

The following pairs show how each change affected short expanded Bootstrap batches. Columns with two values list logical CPU 9 first and CPU 5 second. Speedups are medians of paired reference costs divided by candidate costs. Values above 1× favor the candidate. Each row uses its own reference.

| Reference → candidate | Instructions saved | User cycles | Elapsed time | Faster elapsed passes |
| --- | ---: | ---: | ---: | ---: |
| Joined → Literal | 0.312% | 1.023× / 1.038× | 1.032× / 1.189× | 12 / 16 |
| Group → Direct | 0.811% | 1.011× / 1.011× | 1.001× / 1.009× | 9 / 16 |
| Direct → Jump | 0.168% | 1.014× / 0.989× | 1.016× / 0.951× | 8 / 16 |
| Jump → Both | 0.338% | 0.993× / 0.998× | 0.986× / 0.975× | 6 / 16 |

The combined change saved 1.285% of user instructions on Bootstrap and 0.161% on Bulma against Joined. Rounded median counts fell from 200.58 to 198.00 million and from 254.77 to 254.36 million, respectively. Across both CPUs those percentages agreed to three decimal places.

Against stock sasso 0.23.3, Both reached **2.37× / 2.73× elapsed on Bootstrap** and **4.94× / 5.51× on Bulma** for short expanded batches. These include earlier optimizations. Neither framework reached the 10× target. The shared host was busy during this run. For example, the one-minute load average reached 129.84 with 32 logical CPUs available. Treat small elapsed differences with caution.

The next table compares Both with Joined. Each loop runs 4,096 iterations. The elapsed win count combines all eight pairs on each CPU.

| Expanded input | Batch | User cycles | Elapsed time | Faster elapsed passes |
| --- | --- | ---: | ---: | ---: |
| Bootstrap | Short | 1.026× / 1.023× | 1.022× / 1.088× | 11 / 16 |
| Bootstrap | Long | 0.996× / 0.977× | 0.979× / 0.944× | 7 / 16 |
| Bulma | Short | 0.994× / 1.021× | 0.990× / 1.237× | 8 / 16 |
| Bulma | Long | 1.045× / 0.998× | 1.033× / 0.966× | 8 / 16 |
| [Nested comparisons](../../branch/compare.scss) | Short | 1.445× / 1.452× | 1.502× / 1.392× | 16 / 16 |
| [Nested comparisons](../../branch/compare.scss) | Long | 1.487× / 1.443× | 1.430× / 1.466× | 15 / 16 |
| [Empty strings](../../branch/empty.scss) | Short | 1.250× / 1.238× | 1.183× / 0.972× | 10 / 16 |
| [Empty strings](../../branch/empty.scss) | Long | 1.277× / 1.249× | 1.211× / 1.199× | 16 / 16 |

## What remains?

The [fallback observer](../../branch/fallback.rs) records the syntax and runtime types after evaluating both operands. A function name describes the call site. It does not identify the resolved implementation. The [captured counts](branch-fallback.json) match the totals above in both styles.

| Frequent general comparisons | Count | Share of that framework's general comparisons |
| --- | ---: | ---: |
| Bootstrap, result of `divide()` below a unitless number | 894 | 31.26% |
| Bootstrap, variable in `rem` above a unitless number | 791 | 27.66% |
| Bulma, equality of two percentage variables | 849 | 84.56% |

The two Bootstrap cases account for 1,685 of 2,860 general comparisons. The counts describe frequency, and the cost of each case still needs measurement. The next experiment should separate time spent computing `divide()` from time spent comparing its result. Test mixed unit comparisons and percentage equality independently, preserving Sass coercion, fuzzy equality, source positions and any user overrides. Keep Joined as the reference until framework timings improve consistently.

## Correctness and measurement

* All four candidates matched Joined on 13,841 pinned UTF-8 SCSS inputs per style in [ordinary](branch-spec.json) and [timed](branch-timed-spec.json) builds. Each style includes 10,724 successes and 3,117 errors. The earlier [deep recursion differences from Dart Sass](branch-overflow.json) remain. Each candidate passed 262 unit tests with one ignored.
* The six builds matched stock sasso CSS and stderr across 204 inputs in both styles. The Dart Sass 1.104.1 CSS comparison retains the existing adjustments for Bootstrap's compressed banner and an empty custom property. Seven [source map fixtures](branch-maps.json) matched CSS and VLQ mappings. A late missing-target error also matched.
* The [value matrix](../../tools/branch_matrix.py) checks 144 pairs in both styles, including side effects and operand order. All six builds agreed on all 11 [diagnostics](branch-matrix.json). Ten matched Dart Sass in message, line and column. For `@if $a and (2s > 1px)`, Dart Sass 1.104.1 points at `2s` in column 13. Joined and all candidates point at `>` in column 17 with the same message and line.
* Each CPU and batch length uses eight paired passes with alternating driver order. CPU 5 reverses workload order and starting driver order. Short and long batches compile Bootstrap and Bulma 3 and 12 times, and the loops 10 and 30 times. Elapsed time covers warm parsing, imports, evaluation and emission. Perf user counters include startup and one warmup. The counters for clones and branches run separately.

## Reproduce

Run `python3 tools/branch_report.py` to validate the captures and replay the offline report. Fresh runs require GNU Make 4.3+, patch, Python 3.12+, Rust 1.100.1, Node, npm, Linux perf with user counters and a sibling sasso checkout containing the pinned commit or `SASSO_DIR`. Run benchmarks serially on two available CPUs.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j8 test-branch test-branch-units test-branch-maps test-branch-matrix test-branch-inspect test-branch-fallback
make test-branch-spec
make test-branch-timed-spec
make bench-branch BENCH_ARGS="--cpu 9 --rounds 4"
BRANCH_CONFIRM=1 make bench-branch BENCH_ARGS="--cpu 5 --rounds 4"
BRANCH_LONG=1 make bench-branch BENCH_ARGS="--cpu 9 --rounds 4"
BRANCH_LONG=1 BRANCH_CONFIRM=1 make bench-branch BENCH_ARGS="--cpu 5 --rounds 4"
python3 tools/branch_report.py build --write
```
