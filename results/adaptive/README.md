# Experiment 57 · When should a Sass cache grow?

**Delayed growth nearly eliminated the allocation overhead on distinct colors.** More requested 0.26% extra bytes over Loops on that fixture, down from 23.04% for Pairs. The change retained Bootstrap's 183 hits, with essentially unchanged instruction count against Pairs. On Bulma the extra supported calls saved 0.41% of instructions. This is a memory tradeoff, with no clear general speedup over experiment 56.

[Download the interactive comparison](adaptive.html) and open it locally. Change the reference to compare any build with Loops or Pairs. The slider below the timing tables explores a separate sweep of 12 palette sizes.

## Performance

More against Pairs on CPU 9 and CPU 5, in that order. Positive percentages mean fewer user instructions. Speedups above 1× mean lower cost. Each value is a median of eight paired passes.

| Input | Batch | Instructions saved | User cycles | Elapsed time |
| --- | --- | ---: | ---: | ---: |
| Bootstrap | long | -0.028% | 1.119× / 1.076× | 1.144× / 1.091× |
| Bulma | long | +0.411% | 0.919× / 0.984× | 0.980× / 1.032× |
| Repeated pairs | long | +0.875% / +0.876% | 0.947× / 0.951× | 1.004× / 1.015× |
| 256 distinct colors | long | +0.116% | 1.059× / 0.994× | 1.218× / 1.061× |
| 16 rotating colors | long | -9.031% / -9.030% | 0.904× / 0.942× | 0.906× / 0.916× |
| Bulma brightness | short | +76.302% | 3.632× / 3.974× | 4.759× / 4.242× |
| Bootstrap opaque | short | +45.965% | 1.771× / 1.710× | 1.750× / 1.746× |

The [short batches](adaptive-time.json) and [second CPU](adaptive-time-confirm.json) include stock sasso 0.23.3 for the workloads that also have long runs. Against stock, More reached 2.742× / 2.368× on Bootstrap and 4.789× / 4.324× on Bulma in expanded output. Those ratios include previous experiments. Neither framework reached 10×. Repeating the same two arguments in the [brightness](../../adaptive/brightness.scss) and [opaque](../../adaptive/opaque.scss) fixtures lets More reuse 510 of 512 calls in each. In full Bootstrap, prior hits in the caller already remove most opportunities for `opaque()`.

The [long batches](adaptive-long.json) and [confirmation](adaptive-long-confirm.json) use 12 framework compilations or six color fixture compilations per pass. Short batches use three and two respectively, with six for brightness and four for opaque. Both batch lengths alternate driver order. CPU 5 reverses the workload and starting order. Elapsed time includes warm parsing, imports, evaluation and emission. Perf user counters include startup and one warmup. These runs shared a busy host, so elapsed times and cycle counts varied more than instruction counts.

More won five of eight Bootstrap elapsed comparisons on each CPU in long runs. Its instruction count increased by 0.028%. The size of this timing gain needs confirmation on a quieter machine. On 16 rotating colors the extra work is consistent across both CPUs and batch lengths. Prefer Pairs for that workload.

## When to open a table

All candidates run the [dependency guard from experiment 56](../../chroma/guard.rs) after evaluating the caller's arguments. A changed list or function binding clears the whole cache, including its promotion history. A newly unsupported function stays on the regular evaluator. The [new storage policy](../../adaptive/pool.rs) keeps strong references to input colors only while a miss is evaluated. Completed entries use exact color keys, including spelling, channel bits, alpha and color space.

| Build | How it stores results |
| --- | --- |
| [Loops](../units/README.md) | Reference without the experiment 56 cache |
| [Pairs](../chroma/README.md) | Opens a table on the first eligible numeric result |
| Recent | Holds four results in insertion order. Opens a table on a later overflow if the buffer has had a hit |
| History | Also tracks 64 evicted key fingerprints. A matching fingerprint on a miss allows promotion after the function finishes |
| More | Adds string and color results to History and accepts selected calls to `math.round`, `math.div` and `color.channel` |

The table retains the four buffered results and accepts up to 256 entries per closure and dependency state. Existing entries still serve hits when full. Fingerprints only affect the decision to allocate. A fingerprint match still runs the original function, and returning a result always requires full key equality. Misses avoid the previous allocation of a boxed key by retaining references until a result qualifies. The comparison with Pairs includes that change.

## Which work disappeared?

The [observers](adaptive-counts.json) count expressions in separate builds. All three candidates retained all 55 `contrast-ratio()` and 128 `luminance()` hits on Bootstrap, including the two dependency changes when RFS replaced `divide()`. Five hits were served by the buffer and 178 by the tables. More also stored 102 `opaque()` results in this framework. None repeated on the remaining paths. On Bulma, More reused 53 of 55 `bulmaColorBrightness()` calls without opening a table. This cut `eval_expr` visits from 132,898 to 130,354.

[Allocator traffic](adaptive-traffic.json) in bytes requested per expanded compile. These totals count all requests during one compilation. They do not measure peak resident memory.

| Input | Loops | Pairs | Recent | History | More |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bootstrap | 15,096,378 | 14,727,370 | 14,634,162 | 14,634,834 | 14,636,466 |
| Bulma | 28,520,968 | 28,522,851 | 28,522,851 | 28,522,851 | 28,508,283 |
| [256 distinct colors](../../chroma/distinct.scss) | 1,485,032 | 1,827,185 | 1,488,317 | 1,488,861 | 1,488,861 |
| [16 rotating colors](../../adaptive/spacing.scss) | 988,107 | 460,396 | 991,392 | 485,084 | 485,084 |
| [Two repeated pairs](../../chroma/palette.scss) | 3,230,792 | 412,086 | 408,110 | 408,206 | 409,326 |

On the distinct input More reduced the extra requests over Loops from 342,153 to 3,829 bytes. Recent only needs the four full keys and is slightly smaller. The tradeoff is visible in the 16-color rotation. Recent missed every time. History and More recovered 228 of the 240 hits that Pairs served.

## Reuse distance

The [controlled sweep](../../tools/adaptive_matrix.py) visits every color in the same order for four passes. The interactive slider shows all 12 measured sizes. This is a separate test from the timed 16-color workload, which runs 16 passes.

| Colors per pass | Total calls | Pairs hits | Recent hits | History and More hits |
| ---: | ---: | ---: | ---: | ---: |
| 4 | 16 | 12 | 12 | 12 |
| 5 | 20 | 15 | 0 | 14 |
| 16 | 64 | 48 | 0 | 36 |
| 68 | 272 | 204 | 0 | 140 |
| 69 | 276 | 207 | 0 | 0 |
| 256 | 1,024 | 768 | 0 | 0 |

With five to 68 colors the first repeat promotes the buffer. Only the last four exact results are still available, so the second pass misses the other colors. At 69 the fingerprint for the next input has already been evicted. A single early hit can also promote a mostly distinct stream, as the burst test demonstrates. These limits matter when choosing a policy.

## Where to look next

At the short-run speedups above, reaching 10× against stock would require removing another 73–76% of More's Bootstrap time and 52–57% of its Bulma time. The next experiment should profile the whole compilation again, including parsing, import resolution, evaluation and emission. Quantify how much of each phase could be skipped before expanding the cache further.

## Correctness and limits

* The five builds matched stock sasso CSS and stderr on 216 inputs in both styles. CSS comparisons against Dart Sass 1.104.1 retain the existing adjustments for Bootstrap's compressed banner and an empty custom property. The six [source map fixtures](adaptive-maps.json) include the [dependency change after promotion](../../adaptive/promotion.scss) and the [Bulma brightness loop](../../adaptive/brightness.scss). CSS and VLQ mappings matched, as did a late missing-target error. The cache stays off for source maps.
* The [additional matrix](adaptive-matrix.json) checks 25 inputs per style against stock CSS and stderr and the Dart CSS oracle. It covers full tables, long cycles, changed lists and helpers, explicit warnings, color spelling and alpha, ordered pairs, quoted and unquoted strings, and a [user module](../../adaptive/_mock.scss) under the name `color`. The [extension](../../tools/adaptive_source.py) checks the resolved builtin module and declines that user module.
* All three candidates passed 262 Rust tests each with one ignored. For 13,841 pinned UTF-8 SCSS cases per style, [timed builds](adaptive-timed-spec.json) matched Pairs throughout. The reference recorded 10,724 successes and 3,117 errors per style. In [ordinary builds](adaptive-spec.json), History and More matched Pairs. Recent moved the line 1 `Stack Overflow` column from 685 to 676 on `issue_221260` and from 712 to 703 on `issue_221264` in both styles. These deep recursion cases already differ from [Dart Sass](adaptive-overflow.json).

## Reproduce

Run `python3 tools/adaptive_report.py` to validate the captures and replay the offline report. Fresh runs require GNU Make 4.3+, patch, Python 3.12+, Rust 1.100.1, Node, npm, Linux perf with user counters and a sibling sasso checkout containing the pinned commit or `SASSO_DIR`. Run benchmarks serially on two available CPUs.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j8 test-adaptive test-adaptive-rust test-adaptive-maps test-adaptive-matrix test-adaptive-traffic
make test-adaptive-spec
make test-adaptive-timed-spec
make bench-adaptive BENCH_ARGS="--cpu 9 --rounds 4"
ADAPTIVE_CONFIRM=1 make bench-adaptive BENCH_ARGS="--cpu 5 --rounds 4"
ADAPTIVE_LONG=1 make bench-adaptive BENCH_ARGS="--cpu 9 --rounds 4"
ADAPTIVE_LONG=1 ADAPTIVE_CONFIRM=1 make bench-adaptive BENCH_ARGS="--cpu 5 --rounds 4"
python3 tools/adaptive_report.py build --write
```
