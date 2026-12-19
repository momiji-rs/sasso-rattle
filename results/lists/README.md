# Experiment 28 · Skipping selector lists before extension

The list check avoided **152 of 491** selector-list parses on Bootstrap and **130 of 394** on Bulma, matching [experiment 27's prediction](../hotspots/README.md). Neither framework showed a reliable overall wall-time gain across variants. I would carry forward **after_cache** for further testing. It saved nearly as many instructions as checking earlier and kept the cost of checking repeated extension targets near zero.

## What the compiler can skip

[Experiment 26](../dimensions/README.md) already skips a single simple selector when the active extension plan can rule out every target. Otherwise the compiler can look up a cached result, join the raw selector strings, parse them and check for independent rules. Even an independent rule can incur the cost of storing and rendering typed selectors.

The [new guard](../../lists/guard.rs) requires at least two entries and an active target index. It checks every entry with the existing [conservative scanner](../../output/selector.rs). A possible target or unsupported syntax sends the entire list through the previous path. This includes placeholders, escapes, attribute selectors, functional pseudos and explicit combinators. When all entries pass, the compiler retains the original list and line-break flags. The guard never splits strings on commas.

The [generator](../../tools/lists_source.py) builds two variants. `before_cache` checks before constructing the memoization key. `after_cache` checks only after an unsuccessful lookup or when the list is ineligible for caching. Neither stores the lists it skips. The plan cache accepts at most 16 entries per list.

## Real inputs

All figures below are for a full expanded compile. Speedup divides the previous median by the candidate median. Wall columns show CPU 9 / CPU 5. Negative instruction changes mean less work.

| Input | Check | Lists parsed | Allocation calls saved | Requested bytes saved | Instructions | Wall speedup |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Bootstrap 5.3.8 | Before cache | 491 → 339 | 4,396 | 305,183 | −0.64% | 1.01× / 1.05× |
| Bootstrap 5.3.8 | After cache | 491 → 339 | 4,242 | 304,846 | −0.62% | 0.96× / 0.99× |
| Bulma 1.0.4 | Before cache | 394 → 264 | 5,159 | 271,792 | −0.46% | 1.04× / 0.95× |
| Bulma 1.0.4 | After cache | 394 → 264 | 5,025 | 271,470 | −0.44% | 1.01× / 1.07× |

Bootstrap kept 154 lists raw. Two of those lists would have hit the existing cache, leaving 152 avoided parses. Bulma kept 134 raw and displaced four cache hits. Calls into the actual extension algorithm stayed at 122 and 124. The allocation savings for `after_cache` were 1.64% and 0.65% of total requested bytes. These counters measure allocation requests, not peak memory.

Font Awesome 6.7.2, the large stylesheet and the extension stress case had no successful list checks. Their instruction changes stayed within 0.03% of the reference. On the large stylesheet `after_cache` measured 0.82× and 1.15× despite virtually unchanged instructions. Small timing changes on this shared host are inconclusive.

## Cache order and failed checks

The [controlled inputs](../../tools/lists_bench.py) emit 512 lists of eight entries unless noted. Each has a separate target rule and an extension. In the unique cases the second selector changes on every iteration. The repeated cases reuse one list.

| Case | Before cache instructions | After cache instructions | After cache wall 9 / 5 |
| --- | ---: | ---: | ---: |
| Unique unrelated lists | −44.18% | −43.19% | 1.90× / 2.12× |
| Repeated unrelated list | −15.40% | −13.83% | 1.18× / 1.07× |
| Unique unrelated lists, 32 entries | −46.27% | −46.26% | 2.27× / 2.60× |
| Unique, target first | +0.27% | +0.27% | 1.22× / 1.00× |
| Unique, target last | +2.09% | +2.09% | 1.01× / 1.05× |
| Unique, child combinator last | +4.02% | +4.04% | 0.96× / 0.91× |
| Repeated, target first | +0.92% | +0.09% | 1.00× / 0.91× |
| Repeated, target last | +6.96% | +0.10% | 1.01× / 1.33× |
| Repeated, child combinator last | +6.10% | +0.08% | 1.02× / 1.15× |

In the repeated target-last case, both variants preserved 511 cache hits. `before_cache` still examined 4,096 entries, while `after_cache` examined eight. For a repeated unrelated list both variants check all 512 visits. Its first successful guard skips the insertion that would have made subsequent cache hits possible.

A follow-up could test whether cheaply rejecting unsupported syntax before looking up individual target names reduces the penalty on unique lists. The extra scan would also cost time on successful checks. Even removing that penalty would address only a small fraction of the framework compile.

## Verification

- The [comparison harness](../../tools/lists_bench.py) checked CSS and stderr on 121 successful inputs in expanded and compressed styles. Both candidates matched experiment 26, which matched stock [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). The stock CSS comparison with Dart Sass 1.104.1 uses the [two inherited adjustments](../../tools/storage_bench.py) for compressed Bootstrap banner indentation and the empty custom property in `output_guards`.
- [Guards](../../lists/guards.scss) and [syntax tests](../../lists/syntax.scss) cover multiline and nested selectors, duplicates, placeholders, targets at different positions, escaped commas, non-ASCII text and functional pseudos. The [missing-target case](../../lists/late-error.scss) preserved both full Rust errors. The pinned Dart Sass message and start position agreed in both styles.
- The [observer builds](../../tools/lists_observer.py) compared full Rust source-map JSON, CSS and diagnostics against the disabled guard on 18 inputs per style. All 11 new successful inputs also matched the [Dart Sass oracle](../../lists/oracle.cjs) on the VLQ `mappings` field. That comparison excludes file and URL metadata. The [capture](lists-counts.json) records a digest of each matched mapping.
- Both variants matched experiment 26 on all 13,841 SCSS inputs in each style in the [ordinary optimized build](lists-spec.json) and the [timing configuration](lists-timed-spec.json). Per style, 10,724 cases succeeded and 3,117 returned errors. The before-cache unit driver passed 243 tests with one ignored.

## Reproduce

Measured 2026-12-19 on a shared AMD Ryzen AI MAX+ 395, x86-64 Linux with Rust 1.100.1. All timed drivers used `-O -Cpanic=abort -Ccodegen-units=1` and the scoped allocator. Each process read the entry file once, then parsed, evaluated, imported and emitted expanded CSS anew. Five calibrated ABBA rounds provided ten warmed samples per side. CPU 5 reversed comparison order within each series. Linux perf measured `instructions:u` separately, subtracting a shorter batch to remove startup and warmup costs. Instruction deltas use CPU 9. The two runs agreed within 0.01 percentage points.

Run `python3 tools/lists_report.py` to verify the published data. Fresh captures require GNU Make 4.3+, patch, Python 3.12+, Rust 1.100.1, Node, npm, Linux perf with user counters and a sibling sasso checkout containing the pin, or set `SASSO_DIR`. Choose available CPU IDs and run each benchmark serially.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j3 build/lists-before_cache-run build/lists-after_cache-run build/dimensions-single-run
make -j3 test-lists-spec test-lists-timed-spec test-lists-units
make -j3 test-lists
RUNTIME_PERF=1 make bench-lists BENCH_ARGS="--cpu 9 --rounds 5"
LISTS_CONFIRM=1 RUNTIME_PERF=1 make bench-lists BENCH_ARGS="--cpu 5 --rounds 5"
LISTS_CACHED=1 RUNTIME_PERF=1 make bench-lists BENCH_ARGS="--cpu 9 --rounds 5"
LISTS_CACHED=1 LISTS_CONFIRM=1 RUNTIME_PERF=1 make bench-lists BENCH_ARGS="--cpu 5 --rounds 5"
python3 tools/lists_report.py build
```

[CPU 9](lists.json) · [CPU 5](lists-confirm.json) · [Cache controls 9](lists-cached.json) · [Cache controls 5](lists-cached-confirm.json) · [Decisions and allocations](lists-counts.json)
