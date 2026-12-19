# Experiment 40 · Avoiding intermediate selector structures

**Keep the direct parser as a candidate for selector-heavy work.** It recovers the parse-only regression from sharing immutable sequences. Full Bootstrap and Bulma compiles used only 0.13% and 0.17% fewer instructions respectively. Wall times were too variable to support a general switch. For the 10× goal, the [earlier profile](../profile38/README.md) points to a larger opportunity in argument evaluation and construction.

## Two changes to the Rust compiler

The reference is the `thin` build of [experiment 39](../segments/README.md), which shares both levels of completed selector sequences with `Rc<Vec<T>>`. This experiment keeps that representation and changes when we construct it. The [generator](../../tools/finish_source.py) builds two variants from the same checkout.

1. **`reuse`** combines the last two filtering passes in `@extend`. Previously, pseudo simplification rebuilt every complex selector before discarding those with top-level placeholders. The [new filter](../../finish/filter.rs) moves an unchanged selector and its line-break flag into the output. It drops selectors with top-level placeholders. A pseudo containing `%` or an empty compound still takes the original simplification path, even if another component contains a placeholder. Parsing a pseudo can trip the selector stack guard. As before, the result has no trailing combinators, and an empty result sets `all_placeholders`.
2. **`direct`** includes `reuse` and changes the output of the parser for the `selector.parse()` builtin. It collects [Sass list parts](../../finish/parts.rs) as each compound is parsed. It skips the shared component list and the shared simple list wrappers. It still constructs the simple selectors, normalizes pseudo arguments and preserves trailing combinators. Other callers continue to receive structured selectors from the same parser.

## What the filter saw

The [untimed observer](finish-counts.json) counts each complex selector reaching the filter. The last column counts calls to the original simplifier, which can still drop or modify the selector. Both output styles had identical counts.

| Input | Moved | Dropped directly | Sent to simplifier |
| --- | ---: | ---: | ---: |
| Bootstrap 5.3.8 | 278 | 8 | 0 |
| Bulma 1.0.4 | 385 | 114 | 0 |
| Heavy extension | 403 | 110 | 0 |
| [Ancestor weaving](../../segments/weave.scss) | 768 | 0 | 0 |
| [Mixed selectors](../../finish/mixed.scss) | 4 | 1 | 5 |

## Full compilation measurements

The table shows the median change in user instructions per compilation against experiment 39. Negative values mean less work. The next two columns show the median of reference divided by `direct` in each pass, on CPU 9 / CPU 5. Higher ratios are faster. The two CPUs agreed on the instruction changes to the precision shown.

| Input | `reuse` instructions | `direct` instructions | `direct` user cycles | `direct` wall time |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap | −0.164% | −0.130% | 0.977 / 1.020 | 0.953 / 0.856 |
| Bulma | −0.200% | −0.170% | 1.014 / 1.019 | 1.083 / 1.120 |
| Heavy extension | −1.391% | −1.305% | 1.050 / 1.047 | 1.087 / 1.055 |
| Ancestor weaving | −2.792% | −2.673% | 1.046 / 1.035 | 1.143 / 1.098 |
| Parse only | ≈0% | −3.100% | 1.035 / 1.022 | 1.030 / 0.997 |
| Bootstrap compressed | −0.163% | −0.130% | 1.021 / 1.011 | 1.077 / 0.999 |
| Bulma compressed | −0.200% | −0.170% | 1.003 / 1.002 | 1.053 / 1.108 |
| Parse only compressed | ≈0% | −3.127% | 1.037 / 1.017 | 0.982 / 1.027 |

The shared machine was heavily loaded and some runs overlapped builds and tests. In the [parse control](../../segments/parse.scss), `reuse` never calls the filter, yet its wall ratio ranged from 0.930 to 1.090 in expanded mode. Bootstrap expanded was slower with `direct` on both CPUs and won only 9/20 passes. Its cycle ratio changed direction across CPUs. Bulma won 13/20 passes. The data cannot establish a general speedup on frameworks.

The clearer result is the effect on work performed. The `direct` build used fewer instructions on all 20 passes per input. Heavy extension and ancestor weaving used fewer cycles in 17/20 and 16/20 passes respectively. For 512 calls to `selector.parse()`, the extra comparison against the pre-sharing `owned` build of [experiment 37](../tailguard/README.md) found **1.859% fewer instructions** in expanded mode and **1.875% fewer** in compressed mode. This recovers the instruction regression from introducing shared storage.

### Allocation requests in expanded mode

Separate binaries count calls within the scoped allocator. The two new variants had the same allocation counts on both frameworks, heavy extension and ancestor weaving. The parse-only control had identical allocation counts on `thin` and `reuse`.

| Input | Total requests, thin → direct | Change | Requested bytes, change | Requests in extension, change |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap | 228,204 → 225,536 | −1.17% | −0.97% | −4.91% |
| Bulma | 424,460 → 420,397 | −0.96% | −0.76% | −3.35% |
| Heavy extension | 92,725 → 89,370 | −3.62% | −3.75% | −3.91% |
| Ancestor weaving | 157,927 → 147,943 | −6.32% | −6.30% | −6.77% |
| Parse only | 25,213 → 22,141 | −12.18% | −12.87% | No extension |

The parse control saves six requests per call. The older owned layout made [23,165 total requests](../segments/segments-counts.json). Font Awesome used six fewer requests and the large stylesheet's count stayed unchanged.

## Correctness

* All three builds matched stock sasso's CSS and stderr on 161 inputs in both styles. The live Dart Sass 1.104.1 CSS check kept the [previous two adjustments](../../tools/storage_bench.py) for the compressed Bootstrap banner and an empty custom property. The new mixed fixture needed neither adjustment.
* [Normal builds](finish-spec.json) and [timing builds](finish-timed-spec.json) matched experiment 39 on 13,841 UTF-8 SCSS cases per variant and style, including 10,724 successes and 3,117 errors. This checks for regressions and preserves existing differences from Dart Sass. The [unit suites](../../finish/checks.rs) passed 259 tests on `reuse` and 260 on `direct`, with one ignored in each. They compare the old and new filters structurally, including empty results, line breaks and trailing combinators.
* The [map drivers](../../tools/finish_maps.py) agreed on full source map JSON, CSS and diagnostics. The 72 selector combinations and four additional fixtures matched Dart Sass's CSS and VLQ mappings in both styles. The late missing target matched its message and start location. The drivers retain experiment 39's debug assertion table cleanup.
* [Empty selector input](../../finish/error.scss) exposes an inherited diagnostic difference. All three builds match Dart Sass's first error line and start position but omit the embedded selector snippet in the message. [Recorded messages and source map digests](finish-maps.json)

## Reproduce

Measured on 2026-12-19 with Rust 1.100.1, x86-64 Linux and an AMD Ryzen AI MAX+ 395. The reference uses [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a) with the changes through experiment 39. The original sasso checkout is unchanged.

Each [pass](../../tools/finish_bench.py) runs each build once. The order alternates for ten passes per CPU. [CPU 5](finish-time-confirm.json) reverses the workload order and the initial build order from [CPU 9](finish-time.json). Each process reads its entry point once and performs one warmup compile. The internal timer covers four full expanded framework compiles, three compressed framework compiles, 16 extension or weaving compiles, or 64 parse-control compiles. Each compile has fresh evaluator state. User counters include startup and warmup, normalized by total compiles. Timed builds use `-O -Cpanic=abort -Ccodegen-units=1` and the scoped allocator.

Run `python3 tools/finish_report.py` to verify the published data offline. For fresh measurements use [experiment 39's prerequisites](../segments/README.md#reproduce) and two available CPUs. Run the benchmarks serially.

```sh
make -j6 test-finish test-finish-units test-finish-spec test-finish-timed-spec test-finish-maps
make bench-finish BENCH_ARGS="--cpu 9 --rounds 5"
FINISH_CONFIRM=1 make bench-finish BENCH_ARGS="--cpu 5 --rounds 5"
python3 tools/finish_report.py build
```
