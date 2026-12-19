# Experiment 44 · Can a Sass rule go straight to its destination?

**Yes, for a completed block.** Passing single rules directly to the parent and simplifying selector construction reduced Bootstrap's allocation requests by **4.94%** and user instructions by **2.76%**. Font Awesome used **10.96% fewer allocations** and **7.85% fewer instructions**. The three-string loop ran about twice as fast, winning all 20 longer paired comparisons. The most extension-heavy case saw little change.

## Where the intermediate work went

The baseline is [experiment 43's `stable` build](../utility/README.md). Each Rust variant adds one change to the previous one. The [source generator](../../tools/leaf_source.py) applies all three to a private copy of the evaluator. None of the changes depend on framework names.

1. **`class`** recognizes a single ASCII class with no parent outside keyframes. The name starts with a letter or underscore and continues with letters, digits, underscores or hyphens. A trailing space or tab before the brace is common in the parser's template. The recognizer ignores that padding and truncates the owned result in place. A literal is copied once. Escapes, lists, placeholders, nesting and other syntax retain the regular validation and resolution path.
2. **`block`** waits until a rule body finishes successfully. If it has selectors and items, no earlier flush and no nested output, the [sink](../../leaf/direct.rs) receives a single ordinary rule. A top-level rule skips both the temporary node vector and the vector used to replace interior group markers. A nested rule still flushes its parent's pending declarations. An at-rule body retains its grouping policy. A parent split around a nested rule still uses the full ordering logic.
3. **`join`** recognizes a left-associated sum of three string variables inside a selector interpolation. The two Sass additions would each create a buffer and then copy its text into shared storage. Interpolation discards the final quotation flag, so the three raw strings can go straight into the selector buffer. All three reads must succeed before the first write. A number, missing variable, function call or different expression shape uses ordinary evaluation. The original character counts still locate interpolation errors.

The evaluator keeps each final `OutNode::Rule`, the source positions and the number of extensions registered when the rule began. A later `@extend` can still rewrite selectors. Writing final CSS during evaluation would commit to a selector too soon.

## Coverage and allocation traffic

Counts overlap. One rule can take all three paths. The Utilities API entry imports Bootstrap's functions, variables, maps, mixins and utilities, then generates the actual utility classes.

| Expanded input | Rules evaluated | Direct classes | Single blocks | Three-string joins |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap 5.3.8 | 2,679 | 1,885 | 2,295 | 1,349 |
| Utilities API | 1,349 | 1,335 | 1,349 | 1,349 |
| Bulma 1.0.4 | 4,454 | 1,697 | 3,990 | 0 |
| Font Awesome 6.7.2 | 2,040 | 2,003 | 2,038 | 0 |
| Large stylesheet | 6,000 | 800 | 5,200 | 0 |
| Heavy extension | 178 | 84 | 94 | 0 |

The [allocation counters](leaf-counts.json) confirm the change in representation. Across every measured case in both styles, `block` saved exactly one allocation per completed single block plus one more for each top-level block. On Bootstrap this is 2,295 + 721 = 3,016 fewer allocation requests than `class`. Joining the three strings skipped 6,745 expression visits, five per hit. The final emitter and extension pass recorded identical allocation traffic in all four builds.

Memory is the median [peak RSS](leaf-memory.json) of five separate processes per variant. Requested bytes measure the total volume allocated during one compile. Both tables below compare with experiment 43.

| Input | Allocation requests | Change | Requested bytes | Peak MiB |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap | 218,583 → 207,780 | −4.94% | −6.80% | 22.71 → 21.64 |
| Utilities API | 68,832 → 59,572 | −13.45% | −13.65% | 10.89 → 10.27 |
| Flat class | 16,455 → 10,311 | −37.34% | −38.94% | 7.44 → 6.43 |
| Three strings | 28,766 → 12,382 | −56.96% | −42.41% | 7.66 → 6.57 |
| Bulma | 381,247 → 373,952 | −1.91% | −4.99% | 39.28 → 37.69 |
| Font Awesome | 55,205 → 49,153 | −10.96% | −15.75% | 11.48 → 10.48 |
| Large stylesheet | 75,777 → 69,777 | −7.92% | −18.44% | 15.73 → 13.84 |
| Heavy extension | 92,725 → 92,565 | −0.17% | −0.68% | 11.86 → 11.78 |

## Complete compiles

Each instruction column gives the change from `stable` on CPU 9. The two ratio columns compare `join` with `stable` on CPUs 9 / 5. Each number is the median of ten paired reference / candidate samples. Ratios above one mean faster. The harness alternates build order and reverses case order on the second CPU.

| Input | Class | Block | Join | Wall ratio | User cycle ratio |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bootstrap | −1.23% | −1.51% | −2.76% | 1.335 / 1.118 | 1.066 / 1.066 |
| Utilities API | −2.17% | −2.60% | −5.71% | 1.105 / 1.174 | 1.102 / 1.142 |
| Flat class | −22.01% | −28.66% | −28.58% | 1.624 / 1.298 | 1.613 / 1.251 |
| Three strings | −15.35% | −19.43% | −40.45% | 1.942 / 2.262 | 2.059 / 2.113 |
| Bulma | −1.08% | −1.48% | −1.45% | 0.981 / 1.132 | 1.017 / 1.108 |
| Font Awesome | −6.22% | −7.91% | −7.85% | 1.236 / 1.237 | 1.222 / 1.268 |
| Large stylesheet | −1.13% | −2.28% | −2.29% | 1.032 / 1.167 | 1.092 / 1.060 |
| Heavy extension | −0.27% | −0.37% | −0.37% | 0.950 / 0.980 | 0.931 / 0.990 |
| Bootstrap compressed | −1.22% | −1.50% | −2.75% | 1.058 / 1.066 | 1.036 / 1.055 |
| Utilities API compressed | −2.18% | −2.61% | −5.73% | 1.246 / 1.035 | 1.116 / 1.080 |

The [flat](../../leaf/flat.scss) and [three-string](../../leaf/join.scss) controls both emit 2,048 rules. The latter saved 16,384 allocations. Exactly 10,240 of those savings came from the last change alone. On Bulma and Font Awesome there were no eligible string joins. The simpler `block` build had a small instruction advantage over `join` on both.

## Distance to 10×

The [longer comparison](../../tools/leaf_stock.py) includes [stock sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). The first three columns after the input name measure this experiment alone. Wins count faster wall times. The final two columns include all prior changes carried into this build.

| Input | Wall vs 43 | Wins | Cycles vs 43 | Wall vs stock | Cycles vs stock |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bootstrap | 1.012 / 1.124 | 14/20 | 1.050 / 1.134 | 2.539 / 2.503 | 2.502 / 2.582 |
| Bulma | 0.991 / 1.052 | 11/20 | 0.995 / 1.049 | 4.772 / 5.010 | 4.966 / 4.923 |
| Utilities API | 1.081 / 1.036 | 15/20 | 1.088 / 1.058 | 1.763 / 1.668 | 1.760 / 1.745 |
| Large stylesheet | 1.112 / 1.150 | 17/20 | 1.095 / 1.125 | 1.248 / 1.144 | 1.232 / 1.166 |
| Three strings | 2.170 / 1.977 | 20/20 | 2.129 / 1.972 | 2.267 / 2.198 | 2.244 / 2.151 |
| Font Awesome | 1.248 / 1.056 | 14/20 | 1.236 / 1.091 | 1.258 / 1.102 | 1.309 / 1.148 |
| Heavy extension | 0.981 / 1.001 | 8/20 | 0.992 / 1.003 | 1.372 / 1.391 | 1.393 / 1.404 |

Bootstrap won 19 of 20 user cycle comparisons against experiment 43. The wall ratios varied considerably between the two batch lengths, especially on CPU 9. Bulma split directions and heavy extension won only eight wall comparisons. Keep `join` as a candidate for class-heavy workloads. Reaching 10× stock in user cycles would still require cutting roughly **74–75% of Bootstrap cycles** and **50–51% of Bulma cycles**.

The heavy extension control spent 85,711 of its 92,565 allocation requests in extension handling. Bootstrap and Bulma still made 54,288 and 121,344 extension allocations respectively. The next useful experiment is to count how many candidate selector combinations are discarded after construction. Test whether those candidates can be rejected earlier while preserving registration order and specificity. Allocation counts alone cannot predict the cycle saving.

## Correctness

* [Normal](leaf-spec.json) and [timed](leaf-timed-spec.json) builds compare each variant with experiment 43 in both styles on 13,841 UTF-8 SCSS cases. Both runs found zero differences, with 10,724 successes and 3,117 errors per style. Each build passed 257 Rust tests with one ignored.
* The regular drivers compare CSS and stderr against stock sasso across 180 inputs in both styles. The [live Dart Sass 1.104.1 check](../../tools/storage_bench.py) retains two earlier adjustments for Bootstrap's compressed banner and an empty custom property. The [1,348-rule extension matrix](../../tools/output_matrix.py) covers earlier and later registrations, similar names, placeholders, lists and pseudo-classes.
* The [source map check](../../tools/leaf_maps.py) includes 48 cases crossing suffixes, whitespace and nesting, plus the earlier 72 selector combinations. [Grouping](../../leaf/groups.scss) covers rules separated by nested output and `@at-root`. [Mixed values](../../leaf/values.scss) exercise arithmetic, Unicode, selector lists, a pseudo-class and a function with a side effect. CSS and VLQ mappings matched Dart Sass. All four debug drivers agreed on map JSON and diagnostics. Two undefined variable errors matched Dart Sass’s message and location with and without maps.
* A [separate reduced case](../../leaf/invisible.scss) exposed an inherited blank-line difference. When a rule contains an `@at-root` rule followed by an empty nested rule, Dart Sass leaves a blank line before the next top-level rule. Stock sasso and every candidate omit that blank line. Compressed output agrees. The [record](leaf-maps.json) captures both live strings separately from the 180-input comparison.

## Reproduce

Measured on 2026-12-19 on x86-64 Linux, AMD Ryzen AI MAX+ 395, Rust 1.100.1. Release drivers use the scoped allocator and `-O -Cpanic=abort -Ccodegen-units=1`. Processes read their entry once, warm up once, then parse, evaluate and serialize from scratch on each iteration. The internal timer excludes startup and warmup. User-mode performance counters include both. The host was heavily loaded and some builds and tests overlapped the first timing run.

| Raw samples | CPU 9 | CPU 5 |
| --- | --- | --- |
| Four builds | [first](leaf-time.json) | [reverse](leaf-time-confirm.json) |
| Longer batches with stock | [first](leaf-stock.json) | [reverse](leaf-stock-confirm.json) |

Check the published data offline with `python3 tools/leaf_report.py`. For new captures, follow [experiment 39's setup](../segments/README.md#reproduce) and select two available CPUs.

```sh
make -j6 test-leaf test-leaf-units test-leaf-spec test-leaf-timed-spec test-leaf-maps
for target in bench-leaf bench-leaf-stock; do
  make "$target" BENCH_ARGS="--cpu 9 --rounds 5"
  LEAF_CONFIRM=1 make "$target" BENCH_ARGS="--cpu 5 --rounds 5"
done
make bench-leaf-memory BENCH_ARGS="--cpu 9 --rounds 5"
python3 tools/leaf_report.py build
```
