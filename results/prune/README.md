# Experiment 45 · Which selector combinations can we skip?

**Most of the saving came from recognizing a simple replacement.** On the heavy `@extend` workload, the [experiment 44](../leaf/README.md) compiler sent 4,121 selector entries through its final coverage checks and retained all of them. It also built general combinations for hundreds of targets that only required a direct replacement. Avoiding that work reduced whole-compile user instructions by **14.44%** and allocation requests by **28.28%**. Bootstrap and Bulma each saved about **0.55%** of instructions.

## Where the candidates went

An [independent observer](../../tools/prune_observer.py) instruments the previous algorithm. It records component combinations, woven results before and after text deduplication and calls to `trim_breaks`. The latter checks original status, specificity and superselector coverage. A list longer than 100 skips those checks and is counted separately. The [new counters](prune-counts.json) measure the same workloads in the complete candidate. Counts are dynamic visits, so the same selector can occur in multiple passes.

| Expanded input | Attempts | Whole selector misses | Bare replacements handled | Previous woven results → new | Previous trim input → dropped |
| --- | ---: | ---: | ---: | ---: | ---: |
| Heavy extension | 721 | 91 | 498 | 1,252 → 256 | 4,121 → 0 |
| Bootstrap 5.3.8 | 696 | 369 | 59 | 194 → 76 | 331 → 0 |
| Bulma 1.0.4 | 696 | 316 | 48 | 506 → 379 | 532 → 0 |
| Ancestor weaving | 861 | 285 | 0 | 1,248 → 1,248 | 1,535 → 0 |
| Three axes | 24 | 0 | 0 | 648 → 648 | 648 → 0 |

The previous algorithm kept every woven result in these five cases at the per-complex deduplication step. It also kept every entry at the later coverage check. Those steps can still matter. The [module and placeholder fixture](../../extend/guards.scss) discarded two of 80 trim inputs. The [conflicting ID and element fixture](../../prune/conflicts.scss) produced no result for two of seven unification attempts. The [repeated registration fixture](../../prune/flags.scss) discarded three duplicate bare candidates. Removing the general checks would change behavior.

## Three cumulative Rust builds

The [generator](../../tools/prune_source.py) starts from the previous `join` build. The [implementation](../../prune/paths.rs) changes selector expansion within a fresh compilation. No persistent cache or extra runtime dependency is involved.

1. **`miss`** checks whether any simple selector can match an active target before converting the whole selector to the weaving representation. On partial matches it repeats the test per component, before building replacement lists. Functional pseudos stay eligible for ordinary recursive evaluation because an argument can mention a target. The caller's work budget still applies.
2. **`bare`** handles a standalone simple selector with no combinator and no functional pseudo. Each applicable extender is already the full product. The code marks matched registrations, checks combinator validity, deduplicates by rendered text in encounter order and preserves both line breaks and module-local original status. In the heavy case this step alone saved **23,850 allocations** over `miss`.
3. **`stream`** visits the remaining component combinations one at a time. The first component varies fastest, preserving Sass ordering. A one-component path goes straight to the consumer. Longer paths use one reusable vector of references and the original weaving algorithm. Each axis is completed before applying the original 100,000-product threshold. Per-simple choices inside compounds and final trimming are unchanged.

The [three-axis control](../../prune/product.scss) builds 24 selectors, each with 27 combinations. All 648 survive. Streaming saved 4,440 allocations while preserving every result. The first two changes increased instructions slightly on this control because all components had matches.

## Full compilation

The first three columns show changes in user instructions on CPU 9 from experiment 44. The ratios compare `stream` with experiment 44 on logical CPUs 9 / 5. Each ratio is the median of ten paired reference / candidate samples. Above one means faster. Output is expanded unless marked compressed.

| Input | Miss | Bare | Stream | Wall ratio | User cycle ratio |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bootstrap | −0.27% | −0.51% | −0.55% | 1.024 / 0.860 | 1.018 / 1.031 |
| Bulma | −0.25% | −0.44% | −0.55% | 1.086 / 0.929 | 0.985 / 1.009 |
| Heavy extension | −0.08% | −13.79% | −14.44% | 1.237 / 1.163 | 1.169 / 1.149 |
| Weaving | −4.27% | −4.16% | −8.40% | 0.968 / 1.136 | 1.077 / 1.116 |
| Three axes | +0.62% | +0.65% | −1.71% | 1.114 / 0.911 | 1.024 / 1.024 |
| Registration matrix | −0.32% | −1.25% | −1.52% | 0.881 / 0.932 | 0.971 / 0.958 |
| Large stylesheet | ≈0% | ≈0% | ≈0% | 0.644 / 1.109 | 0.947 / 0.976 |
| Font Awesome | ≈0% | ≈0% | ≈0% | 0.745 / 0.996 | 0.934 / 1.015 |
| Bootstrap compressed | −0.27% | −0.51% | −0.55% | 0.993 / 1.014 | 0.988 / 0.990 |
| Bulma compressed | −0.25% | −0.44% | −0.56% | 1.039 / 0.922 | 0.980 / 0.979 |

The [allocation counters](prune-counts.json) track requests made by the compiler. A separate [memory run](prune-memory.json) samples peak RSS over five fresh processes per build. The extension phase alone went from 85,711 to 59,532 requests on heavy extension (−30.54%), from 54,288 to 43,997 on Bootstrap (−18.96%) and from 121,344 to 110,535 on Bulma (−8.91%).

| Expanded input | Allocation requests | Change | Requested bytes | Peak MiB |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap | 207,780 → 197,489 | −4.95% | −3.74% | 21.60 → 21.08 |
| Bulma | 373,952 → 363,143 | −2.89% | −2.07% | 37.66 → 37.08 |
| Heavy extension | 92,565 → 66,386 | −28.28% | −25.32% | 11.86 → 10.16 |
| Weaving | 157,639 → 129,398 | −17.91% | −19.21% | 14.55 → 12.66 |
| Three axes | 71,991 → 67,551 | −6.17% | −6.92% | 10.67 → 10.36 |
| Registration matrix | 49,355 → 46,254 | −6.28% | −4.51% | 8.88 → 8.73 |
| Large stylesheet | 69,777 → 69,777 | +0.00% | +0.00% | 13.80 → 13.78 |
| Font Awesome | 49,153 → 49,142 | −0.02% | −0.01% | 10.45 → 10.48 |

## Longer batches and the 10× goal

The [longer comparison](../../tools/prune_stock.py) includes [stock sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). Wins count faster wall times against experiment 44. The last two columns include the previous compiler changes.

| Input | Wall vs 44 | Wins | User cycles vs 44 | Wall vs stock | User cycles vs stock |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bootstrap | 1.001 / 0.959 | 8/20 | 0.995 / 0.985 | 2.746 / 2.580 | 2.364 / 2.409 |
| Bulma | 1.142 / 1.075 | 15/20 | 1.038 / 1.025 | 8.150 / 5.433 | 4.832 / 4.762 |
| Heavy extension | 1.267 / 1.190 | 15/20 | 1.148 / 1.167 | 1.540 / 1.708 | 1.597 / 1.599 |
| Weaving | 0.954 / 1.174 | 12/20 | 1.082 / 1.085 | 1.188 / 1.321 | 1.378 / 1.419 |
| Three axes | 1.237 / 1.033 | 15/20 | 1.059 / 1.032 | 2.206 / 1.727 | 1.921 / 1.803 |
| Registration matrix | 0.997 / 0.906 | 9/20 | 1.008 / 1.004 | 3.324 / 3.301 | 3.215 / 3.129 |
| Large stylesheet | 0.944 / 1.063 | 10/20 | 0.980 / 0.990 | 1.432 / 1.228 | 1.212 / 1.201 |
| Font Awesome | 1.024 / 1.129 | 13/20 | 1.000 / 1.036 | 1.377 / 1.374 | 1.271 / 1.318 |

Heavy extension used fewer user cycles in all 20 passes against experiment 44. Its wall ratio reached **1.19–1.27×** and peak RSS fell by 1.70 MiB. The registration matrix moved little in cycles despite a wall slowdown on CPU 5. Bootstrap lost 12 of 20 wall comparisons and Bulma won 15. The instruction savings on both frameworks were small. Keep this as a targeted extension optimization.

CPU 9's 8.15× wall result for Bulma versus stock fell to 5.43× on CPU 5. Even the large stylesheet with zero extension calls showed substantial wall variation. For a steadier estimate, the user cycle ratios were 4.76–4.83× for Bulma and 2.36–2.41× for Bootstrap. Reaching 10× in that metric would require removing another 52% and 76% of current cycles respectively.

The next high-value measurement is the number of superselector comparisons and repeated specificity calculations inside `trim_breaks`. Its output was identical in size to its input on the main workloads. Measuring those costs before changing the coverage algorithm would show whether a quick rejection test can help. A fresh whole-compiler profile would also establish the ceiling for that work.

## Correctness

* [Normal builds](prune-spec.json) and [timed builds](prune-timed-spec.json) ran 13,841 UTF-8 SCSS cases per variant and style against experiment 44, including 10,724 successes and 3,117 errors. The timed builds matched throughout. In normal builds, `bare` and `stream` reported the same stack overflow nine columns earlier on `issue_221260` and `issue_221264` in both styles. Those eight location differences are the only changes. The [live Dart stack probes](prune-overflow.json) record the independent baseline errors.
* All four drivers matched stock CSS and stderr on 183 inputs in both styles. The [live Dart Sass 1.104.1 comparison](../../tools/storage_bench.py) retains the existing adjustments for the compressed Bootstrap banner and an empty custom property.
* The [map check](../../tools/prune_maps.py) compared 24 combinations of one to four components, three combinators and two registration orders, plus the earlier 72 selector combinations and six other fixtures. CSS and VLQ mappings matched Dart Sass. All debug drivers agreed on full map JSON and diagnostics. Missing extension targets and undefined variables matched Dart's messages and locations with and without maps.
* A [separate fixture](../../prune/breaks.scss) combines multiline lists, repeated registration, self-extension and pseudo arguments. Stock and all candidates agree. Compared with Dart Sass they differ in an expanded line break and the order inside `:is()` and `:not()` in both styles. [Captured strings and map digests](prune-maps.json)
* Each variant passed 259 Rust tests with one ignored. The [additional tests](../../prune/checks.rs) compare streamed and eager weaving including line-break flags and check when an empty next axis matters at 100,000 and 100,001 choices.

## Reproduce

Measured on 2026-12-19 on an AMD Ryzen AI MAX+ 395 running x86-64 Linux and Rust 1.100.1. Timed executables use the scoped allocator and `-O -Cpanic=abort -Ccodegen-units=1`. The driver reads the entry once, warms up once, then parses, evaluates and emits from scratch on each iteration. User-mode counters include startup and warmup. The internal timer excludes both. The [harness](../../tools/prune_bench.py) alternates build order and reverses initial build order and workload order on CPU 5. The shared host was heavily loaded and some tests and builds overlapped the measurements.

| Raw samples | CPU 9 | CPU 5 |
| --- | --- | --- |
| Four builds | [first](prune-time.json) | [reverse](prune-time-confirm.json) |
| Longer batches with stock | [first](prune-stock.json) | [reverse](prune-stock-confirm.json) |

Check the captures offline with `python3 tools/prune_report.py`. To reproduce, follow [experiment 39's setup](../segments/README.md#reproduce) and select two available CPUs.

```sh
make -j6 test-prune test-prune-units test-prune-spec test-prune-timed-spec test-prune-maps
for target in bench-prune bench-prune-stock; do
  make "$target" BENCH_ARGS="--cpu 9 --rounds 5"
  PRUNE_CONFIRM=1 make "$target" BENCH_ARGS="--cpu 5 --rounds 5"
done
make bench-prune-memory BENCH_ARGS="--cpu 9 --rounds 5"
python3 tools/prune_report.py build
```
