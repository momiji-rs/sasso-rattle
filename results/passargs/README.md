# Experiment 51 · Where do helper calls copy values?

**Two changes eliminated all 53,198 string value clones attributed to Bulma's function and mixin calls.** They saved 2.32% of user instructions for expanded CSS and 1,155,926 bytes of allocation requests per full compile. The largest repeatable gains were in workloads that repeatedly pass arguments to compiled helpers.

[Download the interactive comparison](passargs.html) and open it locally. Change the reference to Views to see the incremental effect of module reads. The lower table shows which calls copied values, including non-string types.

## Why scope reuse was a low priority here

The reference is [experiment 48's Cold build](../reads/README.md), with no map write changes from experiments 49–50. The [call observer](../../passargs/observer.rs) splits direct function and mixin dispatches from the subset that enters the complete lexical environment. It also counts include resolution separately. Resolution and dispatch overlap, so we omit include resolution from the totals below. Shortcuts that run before the dispatch routines are outside these counts.

| Expanded CSS | Bulma 1.0.4 | Bootstrap 5.3.8 |
| --- | ---: | ---: |
| Function dispatches | 12,744 | 3,652 |
| Direct function frames | 302 | 1,945 |
| Mixin dispatches | 4,416 | 996 |
| Direct mixin frames | 540 | 996 |
| All entries to the callable environment | 842 | 2,997 |
| Bytes requested in binding and environment operations | 11,908 | 73,129 |
| String clones in the two dispatch phases | 53,198 | 0 |

Bulma entered a full frame on **4.91%** of its 17,160 direct dispatches. The general binder already drains owned positional arguments into the callee. Bootstrap entered 2,941 direct frames plus 56 entries through first-class call paths. Both candidates preserve the frame counts, argument evaluation order and closure machinery.

## What changed

1. **Views** passes borrowed positional arguments through [compiled helper calls](../../passargs/gather.rs), map rows and the declaration mixin. Each supported template has at most eight inputs. Its scratch array holds references to existing values, including literal defaults and the current map row. A property helper with more than eight arguments falls back to the interpreter. The old code cloned values into temporary vectors, even when one helper immediately read them and returned.
2. **Member** adds [live module string reads](../../passargs/member.rs). A local string is appended under a short immutable borrow. The lookup runs on every use, so reassignment remains visible. Forwarded variables still resolve through the original module lookup. Other types follow normal slash conversion and checked interpolation.

The [untimed counters](passargs-counts.json) assign each explicit `Value::clone` to the innermost marked compiler phase and rendering step. They group calls by name across modules. Cloning a string here increments a reference count. Moving a Rust value and cloning an individual field are outside this metric.

| Bulma, expanded | Cold | Views | Member |
| --- | ---: | ---: | ---: |
| Strings gathered by buildHslaString | 10,431 | 0 | 0 |
| Strings gathered by register-vars | 8,445 | 0 | 0 |
| Strings passed to property helpers | 16,848 | 0 | 0 |
| Module strings read inside templates | 17,474 | 17,474 | 0 |
| String clones in the two call phases | 53,198 | 17,474 | 0 |
| All value clones across the compile | 190,549 | 154,526 | 137,052 |
| Allocation requests | 329,754 | 322,517 | 322,517 |
| Requested bytes | 31,111,014 | 29,955,088 | 29,955,088 |

The 299 additional non-string clones saved by Views were numbers, lists and calculations in register-vars. Member removes the remaining string reference counts without reducing requested bytes any further. The function phase still clones 932 colors and 537 unitless numbers. Across the whole compile the combined version reduces explicit value clones by 28.08%. Allocation totals measure cumulative requests, not peak memory.

## Complete compiles

Pairs give logical CPU 9 then CPU 5. Speedups are median ratios of paired costs, Cold divided by the candidate. Values above 1× indicate lower cost.

| Short batches | Views instructions saved | Member instructions saved | Views elapsed | Member elapsed |
| --- | ---: | ---: | ---: | ---: |
| Bulma | 1.44% | 2.32% | 0.98× / 1.01× | 0.96× / 1.06× |
| Bulma compressed | 1.44% | 2.32% | 1.06× / 0.95× | 1.16× / 0.99× |
| Bootstrap | 0.01% | 0.01% | 0.99× / 0.94× | 1.01× / 0.96× |
| [Declaration mixin](../../output/batch.scss) | 6.48% | 6.68% | 1.16× / 1.17× | 1.19× / 1.21× |
| [Nested helpers](../../plans/compose.scss) | 7.57% | 7.86% | 1.15× / 1.13× | 1.09× / 1.08× |
| [Map to mixin](../../plans/each.scss) | 14.80% | 15.05% | 1.29× / 1.40× | 1.33× / 1.31× |
| [Module strings](../../passargs/direct.scss) | 8.10% | 12.76% | 1.06× / 1.25× | 1.24× / 1.35× |

| Long batches | Views cycles | Member cycles | Views elapsed | Member elapsed |
| --- | ---: | ---: | ---: | ---: |
| Bulma | 1.02× / 1.06× | 0.99× / 1.08× | 1.01× / 1.05× | 0.99× / 1.08× |
| Bootstrap | 0.99× / 1.03× | 0.95× / 1.01× | 0.99× / 1.02× | 0.93× / 1.01× |
| Module strings | 1.18× / 1.11× | 1.23× / 1.28× | 1.16× / 1.12× | 1.23× / 1.28× |

**Carry Views into the next combined experiment.** It captured all the allocation savings, sped up both long Bulma runs and preserved the normal build's diagnostic positions. Member cut more instructions but showed inconsistent framework timings. Even Font Awesome and the large stylesheet showed elapsed variation with unchanged clone and allocation counts. The module string benchmark did benefit consistently from Member. In short expanded batches against stock sasso, Member reached 4.97× / 5.19× on Bulma and 2.52× / 2.40× on Bootstrap, including the earlier compiler changes.

A useful next step is to measure Views and [experiment 50's local map reuse](../writeidx/README.md) together against Cold. The allocation savings occur in different phases. Whether the elapsed gains combine requires a new paired run. Bootstrap's high proportion of full call frames suggests measuring the cost of environment swaps and lookups separately.

## Correctness and measurement

* Both [timed builds](passargs-timed-spec.json) and the ordinary Views build matched Cold on 13,841 pinned UTF-8 SCSS cases per style, including 10,724 successes and 3,117 errors. In the [ordinary Member build](passargs-spec.json), four deeply nested inputs moved existing stack overflow diagnostics in both styles. Issue 221260 moved from column 725 to 685, 221262 from 553 to 530, 221264 from 752 to 712 and 221292 from 552 to 529. [Live Dart Sass results](passargs-overflow.json) already differ on these cases. All other outputs and diagnostics matched.
* All three drivers matched stock CSS and stderr on 196 inputs in both styles. The Dart Sass 1.104.1 CSS comparison retains the previous adjustments for Bootstrap's compressed banner and an empty custom property. The [source map check](passargs-maps.json) matched CSS and VLQ mappings for six files and verified the late missing-target error.
* The [arity fixture](../../passargs/arity.scss) covers eight helper arguments, nine repeated arguments, omitted defaults and map rows. The [module fixture](../../passargs/members.scss) covers changes to local and forwarded values, Unicode, numbers and null. Each new build passed 262 unit tests with one ignored.
* Each batch length uses eight paired passes, alternating driver order on logical CPUs 9 and 5. CPU 5 reverses workload order. Short and long batches compile each framework 3 and 12 times and the module workload 12 and 36 times. Each process reads the entry once. Elapsed time covers warm compiles from parsing through emission including imports. Linux perf user instructions and cycles include startup and one warmup. Allocation and clone counters run in separate executables.

## Reproduce

Run `python3 tools/passargs_report.py` to validate the captures and replay the offline report. Fresh runs require GNU Make 4.3+, patch, Python 3.12+, Rust 1.100.1, Node, npm, Linux perf with user counters and a sibling sasso checkout containing the pinned commit or `SASSO_DIR`. Run benchmarks serially on two available CPUs.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j8 test-passargs test-passargs-units test-passargs-maps
make test-passargs-spec
make test-passargs-timed-spec
make bench-passargs BENCH_ARGS="--cpu 9 --rounds 4"
PASSARGS_CONFIRM=1 make bench-passargs BENCH_ARGS="--cpu 5 --rounds 4"
PASSARGS_LONG=1 make bench-passargs BENCH_ARGS="--cpu 9 --rounds 4"
PASSARGS_LONG=1 PASSARGS_CONFIRM=1 make bench-passargs BENCH_ARGS="--cpu 5 --rounds 4"
python3 tools/passargs_report.py build --write
```
