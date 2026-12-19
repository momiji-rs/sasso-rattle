# Experiment 47 · Borrowing selector components and pseudo names

**Borrowing components and pseudo names reduced whole-compile instructions by 10.85–10.87% on heavy extension and 1.94% on Bulma.** Bootstrap saved just 0.04%. The component-only version matched the previous compiler across the full SCSS comparison. The combined version changed four stack overflow locations in ordinary builds. Both versions remain experimental.

[Download the comparison](comparison.html) and open it locally. Pick an event and a CPU to compare both versions against [experiment 45](../prune/README.md). The allocation views use independent counters.

## What gets copied?

[Experiment 46](../profile46/README.md) attributed 25,031 Bulma allocation requests to superselector checks. Each check converted both selectors to the representation used by the weaving algorithm. Most comparisons only read a few compounds. A second source of requests became apparent after removing that conversion. Looking for pseudo-elements and computing specificity both constructed lowercase strings.

The two builds are cumulative. They keep the order of selector comparisons and the existing trimming cutoff.

* **`borrowed`** uses [a common matcher](../../coverage/compare.rs) over borrowed slices. The parsed representation stores a combinator on the following component, while the weaving representation carries it on the preceding component. Static dispatch reads the appropriate edge in place. The matcher rejects leading and trailing operators on the same paths as before. A closure materializes the relevant parents only when a selector pseudo needs a recursive target.
* **`names`** also compares [legacy pseudo-element names and specificity keywords](../../coverage/names.rs) with ASCII case folding. The vendor-prefix check inspects hyphens and can run directly on the original spelling. This version still parses selector arguments when their contents affect specificity.

## Allocation results

The [allocation counters](coverage-counts.json) count requests reaching the scoped allocator per expanded compile. Each row includes the entire pipeline. Requested bytes measure allocation volume, which differs from peak memory usage.

| Workload | Experiment 45 | Borrowed | With names | Requests saved with names | Bytes saved with names |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bootstrap 5.3.8 | 197,489 | 197,026 | 196,952 | 0.27% | 0.11% |
| Bulma 1.0.4 | 363,143 | 348,597 | 329,754 | 9.19% | 2.22% |
| Heavy extension | 66,386 | 59,778 | 47,900 | 27.85% | 10.05% |
| Ancestor weaving | 129,398 | 111,350 | 102,134 | 21.07% | 15.50% |
| Three axes | 67,551 | 35,031 | 35,031 | 48.14% | 58.64% |
| Selector matrix | 46,254 | 45,796 | 45,640 | 1.33% | 0.43% |

The [detailed observer](../../tools/profile46_extend.py) attributes requests to the nearest marked function inside extension. Its totals reconcile with the phase counts for both CSS styles. The first column of each sequence comes from [the previous profile](../profile46/profile46-extend-9.json).

| Workload | Superselector calls | Superselector requests, 45 → borrowed → names | Specificity calls | Specificity requests, 45 → borrowed → names |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap | 121 | 461 → 0 → 0 | 245 | 74 → 74 → 0 |
| Bulma | 7,266 | 25,031 → 10,499 → 2,705 | 9,329 | 11,032 → 11,032 → 0 |
| Heavy extension | 3,304 | 11,782 → 5,174 → 0 | 3,604 | 6,624 → 6,624 → 0 |

The call counts stayed fixed. On Bulma, keeping names borrowed removed 18,843 additional requests overall, including 7,794 in superselector checks and 11,032 in specificity. Some nested pseudo rules still need owned values. The experiment does not identify the source of every remaining request.

## Full compile measurements

On a shared AMD Ryzen AI MAX+ 395 running x86-64 Linux, Rust 1.100.1 built the timed drivers with the scoped allocator and `-O -Cpanic=abort -Ccodegen-units=1`. Each process reads the entry file once. Each compile includes parsing, imports, evaluation and emission. The timer covers warmed compiles. Perf user events include startup and the warmup compile.

[CPU 9](coverage-time.json) and [CPU 5](coverage-time-confirm.json) each ran eight paired passes per input. The harness alternates executable order and reverses input order on CPU 5. Savings are median per-pass reductions. Speed ratios divide the baseline by the candidate within each pass, then take the median. A ratio above 1 favors the candidate. Pairs show CPU 9 followed by CPU 5.

| Workload | Instructions saved, borrowed | Instructions saved, names | Cycle ratio, names | Elapsed ratio, names |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap | 0.04% | 0.04% | 0.950 / 0.997 | 0.915 / 1.040 |
| Bulma | 1.00% | 1.94% | 1.003 / 1.006 | 0.991 / 0.898 |
| Heavy extension | 4.79% | 10.85–10.86% | 1.050 / 1.037 | 1.030 / 1.042 |
| Ancestor weaving | 7.89% | 10.91% | 1.075 / 1.147 | 1.109 / 1.155 |
| Three axes | 27.84% | 30.59% | 1.340 / 1.365 | 1.362 / 1.370 |
| Selector matrix | 0.26% | 0.34% | 0.984 / 0.951 | 0.935 / 0.927 |
| Bootstrap compressed | 0.04% | 0.04% | 0.963 / 0.975 | 0.963 / 0.933 |
| Bulma compressed | 1.00% | 1.94% | 1.011 / 1.051 | 1.042 / 1.052 |

Both versions avoided the same allocations on the three-axis input. It has no pseudo names to optimize. The additional instruction difference between executables on that case cannot be attributed to a direct reduction in name comparisons. Code generation effects may contribute. Both controls, Font Awesome and the large stylesheet, showed effectively unchanged instruction counts even as elapsed times varied.

### Does a longer batch change the result?

We repeated the three expanded inputs with four times as many timed compiles per process, 12 for each framework and 48 for heavy extension. [CPU 9](coverage-long.json) and [CPU 5](coverage-long-confirm.json) ran eight paired passes each without stock. Wins count how often the combined version used fewer cycles than experiment 45.

| Workload | Borrowed cycle ratio | Combined cycle ratio | Combined cycle wins | Combined elapsed ratio |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap | 1.028 / 1.017 | 1.010 / 0.988 | 7 / 16 | 1.101 / 0.974 |
| Bulma | 1.015 / 1.006 | 1.020 / 1.022 | 11 / 16 | 1.100 / 1.055 |
| Heavy extension | 1.014 / 1.054 | 1.066 / 1.069 | 16 / 16 | 1.045 / 1.076 |

Heavy extension showed a repeatable improvement. Bulma used slightly fewer cycles, but its elapsed ratios changed direction between short and long batches. Bootstrap showed no consistent speedup for the combined version. Host load was high throughout these measurements on 2026-12-19. Small timing changes warrant another run on an idle machine.

[Stock sasso](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a) used **2.35–2.37×** as many user cycles on Bootstrap and **4.66–4.67×** on Bulma as the combined version in the short batches. Extension work alone has limited leverage over those ratios. The [previous profile](../profile46/README.md) points to expression evaluation for Bootstrap and statement and module handling for Bulma.

## Correctness and limits

* The [component differential](../../coverage/checks.rs) compares the converted and borrowed loops on ordered selector pairs including empty selectors, invalid combinator runs, siblings, pseudo-elements and nested pseudos. [Name tests](../../coverage/name_checks.rs) include mixed case, vendor prefixes and Unicode boundaries. The two builds passed 260 and 261 unit tests respectively, with one ignored in each.
* Both versions matched stock CSS and stderr for 184 inputs in expanded and compressed styles. The [Dart Sass 1.104.1 CSS comparison](../../tools/storage_bench.py) retains the existing compressed Bootstrap banner and empty custom property adjustments. The [source map checks](coverage-maps.json) matched CSS and VLQ mappings on eight files, including 72 selector combinations, 24 product cases and the new [pseudo and parent cases](../../coverage/parents.scss). The late missing target error also matched.
* The [normal](coverage-spec.json) and [timed](coverage-timed-spec.json) comparisons ran 13,841 UTF-8 SCSS cases per variant and style against experiment 45. The baseline includes 10,724 successes and 3,117 errors per style. Both timed variants and the ordinary borrowed variant matched exactly. In ordinary builds, the names variant moved stack overflow diagnostics on four deeply nested inputs in both styles. Columns changed from 676 to 725 on issue 221260, 530 to 553 on 221262, 703 to 752 on 221264 and 529 to 552 on 221292. The [live Dart results](coverage-overflow.json) document the existing differences on these inputs. No other output or diagnostic changed.

## Reproduce

Run `python3 tools/coverage_report.py` to verify the stored data and replay the comparison offline. For fresh measurements use GNU Make 4.3+, patch, Python 3.12+, Rust 1.100.1, Node, npm, Linux perf with user counters, and a sibling sasso checkout containing the pinned revision or `SASSO_DIR`. Run the timed commands serially with two available logical CPUs.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j8 test-coverage test-coverage-units test-coverage-maps
make test-coverage-spec
make test-coverage-timed-spec
make bench-coverage BENCH_ARGS="--cpu 9 --rounds 4"
COVERAGE_CONFIRM=1 make bench-coverage BENCH_ARGS="--cpu 5 --rounds 4"
COVERAGE_LONG=1 make bench-coverage BENCH_ARGS="--cpu 9 --rounds 4"
COVERAGE_LONG=1 COVERAGE_CONFIRM=1 make bench-coverage BENCH_ARGS="--cpu 5 --rounds 4"
python3 tools/coverage_report.py build --write
```
