# Experiment 56 · Can a color result survive a change of helper?

**Keep the two-color cache as a candidate for Bootstrap.** Checking captured lists and helper definitions on reuse saved 6.725% of user instructions and cut elapsed time by 5.8–6.7% in long batches. Bulma had no eligible calls. The distinct-color test shows the cost of keeping results that nobody uses.

[Download the interactive comparison](chroma.html) and open it locally. Change the reference to Single to see how much additional work the outer cache removes. The default reference is **Loops** from [experiment 55](../units/README.md), with both numeric result caches off.

## Paired results

Long batches on [CPU 9](chroma-long.json) and [CPU 5](chroma-long-confirm.json), in that order. A speedup above 1× means a lower cost than Loops.

| Input | Cache | Instructions saved | User cycles | Elapsed time |
| --- | --- | ---: | ---: | ---: |
| Bootstrap | Fixed | −0.221% | 0.983× / 0.975× | 1.054× / 1.016× |
| Bootstrap | Single | 6.434% | 0.993× / 1.020× | 0.981× / 1.023× |
| Bootstrap | Pairs | 6.725% | 1.067× / 1.098× | 1.072× / 1.062× |
| Bulma | Pairs | −0.072% | 0.999× / 0.994× | 1.035× / 0.990× |
| [Repeated pairs](../../chroma/palette.scss) | Single | 75.843% | 4.696× / 4.068× | 4.469× / 3.927× |
| Repeated pairs | Pairs | 90.074% | 9.733× / 10.388× | 9.308× / 9.352× |
| [Distinct colors](../../chroma/distinct.scss) | Pairs | −3.165% | 0.928× / 0.954× | 0.925× / 0.944× |

On Bootstrap, Pairs won 6 of 8 elapsed comparisons on each CPU in both short and long batches. The [short run](chroma-time.json) and [confirmation](chroma-time-confirm.json) include stock sasso 0.23.3. Against stock, Pairs reached 3.127× / 2.390× for Bootstrap and 4.962× / 4.794× for Bulma. Those ratios include all previous optimizations. Neither framework reached 10×. The palette repeats two calls to Bootstrap's `contrast-ratio()` 256 times each. Its 510 hits represent unusually high reuse.

Each batch length uses eight paired passes per CPU, alternating build order. CPU 5 reverses workload order and starting order. Short and long batches compile the frameworks 3 and 12 times and the color fixtures 2 and 6 times. Elapsed time covers warm parsing, imports, evaluation and emission. Perf user counters include startup and one warmup. The host was shared, so short timings in particular can vary.

## Cost of misses

Independent [allocator counters](chroma-traffic.json) measure cumulative requests to the scoped allocator during one expanded compilation. Peak resident memory was outside this measurement.

| Input | Allocations, Loops → Pairs | Requested bytes, Loops → Pairs | Change in bytes |
| --- | ---: | ---: | ---: |
| Bootstrap | 196,987 → 190,119 | 15,096,378 → 14,727,370 | −2.44% |
| Bulma | 320,129 → 320,134 | 28,520,968 → 28,522,851 | +0.01% |
| Repeated pairs | 43,583 → 4,648 | 3,230,792 → 412,086 | −87.25% |
| Distinct colors | 18,603 → 18,890 | 1,485,032 → 1,827,185 | +23.04% |

Single requested 14,633,710 bytes on Bootstrap, 93,660 fewer than Pairs. Pairs reduced calls to `call_function` from 3,652 to 2,390 against Loops. It still paid for 102 misses in `opaque()`, which returns a color and cannot populate this numeric cache. The distinct-color fixture filled all 256 slots without one hit and lost every long-batch cycle comparison on both CPUs.

The next experiment should keep a small sample of recent inputs per closure and grow a table only after observing reuse. Compare against Pairs and Loops on the two extremes above, plus palettes with varying numbers of colors and reuse distances. Check how many of Bootstrap's hits survive the smaller working set.

## Why did the first cache miss?

[Experiment 55](../units/README.md) found 240 repeated color arguments in 298 Bootstrap calls to `luminance()`. That count ignored changes to the function's environment. Bootstrap imports its own `divide()`, then imports RFS, which defines another `divide()` in the same scope. The [observer](chroma-counts.json) found that the binding changed after the first two `luminance()` calls.

| Bootstrap, one compile | Loops | Fixed | Single | Pairs |
| --- | ---: | ---: | ---: | ---: |
| Calls to `eval_expr` | 113,329 | 113,329 | 98,811 | 97,711 |
| Old helper detected | — | 296 | 1 | 2 |
| `luminance()` hits | — | 0 | 238 | 128 |
| `contrast-ratio()` hits | — | — | — | 55 |

**Fixed** checks the first set of dependencies for one color. After the replacement it bypasses every subsequent request. **Single** clears that closure's results on a mismatch, then checks the function body against its current bindings. This saves 14,518 expression visits. **Pairs** also accepts two positional colors in order. A hit in `contrast-ratio()` skips both calls to `luminance()`, explaining the drop of 110 inner hits. The two closures detect the same replacement independently. The outer cache saves another 1,100 visits.

## What can be reused?

The [guard](../../chroma/guard.rs) runs inside the pinned evaluator after argument evaluation and existing fast paths. Each lexical closure has a separate table with at most 256 successful numeric results per set of dependencies. Keys preserve channel bits, authored spelling, alpha and color space. Caches live within one compilation. The checker uses the syntax tree and live bindings. Function names in the table above come from instrumentation.

* The root must receive all arguments as positional colors. Only a restricted set of expressions, local writes, conditionals, loops and deterministic builtins qualifies. The checker follows at most two helper levels with four distinct helpers per function. Helper defaults must be numeric literals. Unsupported replacements disable reuse for that closure.
* Each lookup checks weak references to the resolved helper closures and verifies that the builtins remain unshadowed. External variables must be plain numeric lists. The guard checks the identity of the immutable backing storage, separator and brackets. A weak reference keeps the allocation identity unique after a binding changes.
* Global writes, explicit warnings, debugging, unknown calls, star imports, host functions, warning handlers, quiet dependencies, source maps and several CSS contexts disable this path. A miss runs the original interpreter, which deduplicates builtin deprecations by location and message. Only successful numeric returns are stored. The arguments still run on a hit.

## Correctness and limits

* All builds matched stock sasso CSS and stderr on 212 inputs per style. CSS checks against Dart Sass 1.104.1 retain the existing adjustments for Bootstrap's compressed banner and an empty custom property. Six [map fixtures](chroma-maps.json) matched CSS and VLQ mappings, including the [rebind](../../chroma/rebind_color.scss) and [effect](../../chroma/color_effects.scss) cases. The late missing-target diagnostic also matched. Each candidate passed 262 Rust tests with one ignored.
* The [eight additional inputs](../../tools/chroma_matrix.py) exercise the actual Bootstrap functions with a changed list or replaced helper, builtin shadowing, arguments with side effects, a full table, color spelling and alpha, a stateful default and reversed pairs. All matched stock CSS and stderr and the Dart CSS oracle in both styles. The [counters](chroma-matrix.json) show two warnings even when the second argument evaluation precedes a cache hit.
* On 13,841 pinned UTF-8 SCSS inputs per style, [timed builds](chroma-timed-spec.json) matched Loops throughout. Loops reported 10,724 successes and 3,117 errors. [Ordinary builds](chroma-spec.json) differed on two deep recursion cases across all three candidates and both styles. On line 1, the `Stack Overflow` column moved from 676 to 685 for `issue_221260` and from 703 to 712 for `issue_221264`. Both cases already differ from [Dart Sass](chroma-overflow.json). These are diagnostic differences even though all builds reject both inputs.
## Reproduce

Run `python3 tools/chroma_report.py` to validate the captures and replay the offline report. Fresh runs require GNU Make 4.3+, patch, Python 3.12+, Rust 1.100.1, Node, npm, Linux perf with user counters and a sibling sasso checkout containing the pinned commit or `SASSO_DIR`. Run benchmarks serially on two available CPUs.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j8 test-chroma test-chroma-rust test-chroma-maps test-chroma-matrix test-chroma-traffic
make test-chroma-spec
make test-chroma-timed-spec
make bench-chroma BENCH_ARGS="--cpu 9 --rounds 4"
CHROMA_CONFIRM=1 make bench-chroma BENCH_ARGS="--cpu 5 --rounds 4"
CHROMA_LONG=1 make bench-chroma BENCH_ARGS="--cpu 9 --rounds 4"
CHROMA_LONG=1 CHROMA_CONFIRM=1 make bench-chroma BENCH_ARGS="--cpu 5 --rounds 4"
python3 tools/chroma_report.py build --write
```
