# Experiment 20 · How far does a variable read have to search?

**Sharing the locations of local variables across reads and assignments saved 7.38% of Bootstrap's user instructions and 5.17% of Bulma's.** In-process compilation was 1.03–1.04× faster across the two frameworks. The same implementation reached **16.30–16.68×** with 128 nested control blocks accessing five variables in an outer scope. Bootstrap's longest observed chain had nine frames and Bulma's had seven.

These Rust experiments build generated copies of [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). The independent baseline is [experiment 19](../intrinsic/README.md) with all shortcuts and the map position index enabled (`positions-run index`). This tests runtime design. The compiler language stays fixed.

## What gets searched?

[The profiler](../../tools/binding_profile.py) instruments the existing lexical lookup and unitless numeric leaf paths in the previous driver. Each attempted read counts once, including misses. Each table examined counts as one visit. Module-qualified paths and variables already handled by earlier native shortcuts can bypass both paths.

| Entry | Reads | Frame visits | Visits per read | Empty frames visited | Longest active chain |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bootstrap 5.3.8 | 143,024 | 335,011 | 2.34 | 104,670 | 9 |
| Bulma 1.0.4 | 222,166 | 415,455 | 1.87 | 63,988 | 7 |
| Font Awesome 6.7.2 | 12,458 | 20,815 | 1.67 | 4,412 | 3 |

[Visit histograms](binding-counts.json) show 48,737 visits to tables wider than eight entries in Bootstrap and 107,303 in Bulma. That motivated testing larger local frames. Font Awesome resolved 6,610 reads in globals, which remain hash tables in both experiments.

## Remembering the frame at each read

[Experiment 6](../vm/README.md) used a slot hint but still checked every nearer frame. [The new driver](../../tools/binding_source.py) reuses its frame adapter. It routes ordinary variables, simple numeric operands and selected specialized calls through [one resolver](../../bindings/resolve.rs). It records the absolute frame index, the slot and a version in the variable expression. The existing 32-byte AST size limit still holds.

| Mode | Local storage and validity rule | Bootstrap instructions | Bulma instructions |
| --- | --- | ---: | ---: |
| `base` | Hash tables in the modified driver | reference | reference |
| `small` | Up to 8 dense slots, check the slot hint at each frame | −5.34% | −3.84% |
| `wide` | As above with 32 slots | −6.33% | −4.58% |
| `epoch` | Remember the frame until a binding is added or the chain changes | −8.14% | −6.49% |
| `bucket` | Invalidate by name group or chain change | −8.38% | −5.96% |

The last two modes use 32 slots. Larger locals move to a hash table. Each hit reads the current value. An empty push cannot shadow a variable. A pop can leave the frame index out of bounds. Adding a shadow invalidates a location, and replacing the chain invalidates all locations. The resolver also checks the full name and slot bounds. On a miss it walks the scopes normally. The 32-bit clock saturates and disables direct reads before stamps can wrap.

The `bucket` mode groups names by first byte and length into 64 buckets. Bootstrap went from 68,627 direct reads with a single epoch to 99,486 with buckets. Bulma went from 121,093 to 130,363, but the extra checks still **added 0.57%** of instructions relative to `epoch`. A higher hit count alone did not predict a win.

With a new unrelated local every iteration inside 64 blocks, `bucket` was 2.14× / 2.23× faster than `epoch`. Deliberately colliding with one of four outer names reduced this to 1.74× / 1.78×. See the [generated cases](../../tools/binding_cases.py), [CPU 9](binding.json) and [CPU 5](binding-confirm.json). In the raw data `bucket_vs_epoch` compares those modes, `vs_index` compares `bucket` with experiment 19, and other rows use `base`.

## Sharing locations across reads and writes

The [second driver](../../tools/directory_source.py) uses a [256-entry thread-local directory](../../bindings/directory.rs) indexed by the first byte, last byte and length of a variable name. Each entry stores a generation, frame index and slot. Values and references to compiler allocations stay out of this directory. Each access checks the full name. A collision can evict an entry and force another walk.

- `lazy` learns a location on a successful local read. Another AST site can reuse it.
- `bind` also publishes a location when binding a parameter, loop variable or new local, before the first read.
- `write` additionally updates a known local slot on ordinary assignments. Global writes and source-map tracking keep their original paths.
- `expand` raises the dense frame limit from 32 to 64. The first entry over the limit moves the frame to a hash table.

Switching environments for a callable, module or content block expires the directory. Nested compilation needs invalidation on exit too. A [host callback test](../../bindings/checks.rs) exposed a stale read after an inner compile used a matching local name and slot. The evaluator now clears the generation on exit, including when compilation fails. Tests cover both outcomes.

[Untimed counts](directory-counts.json) show 128,875 direct reads out of 141,927 resolved sites in Bootstrap (90.8%) and 192,651 out of 221,639 in Bulma (86.9%). The driver also updated 33,519 and 59,110 local assignments directly. These counts cover calls to the new resolver. The profiler above counts a broader population, including lookups without an AST site.

### Complete in-process compilation

Each cell gives reference median time divided by candidate median time, in CPU 9 / CPU 5 order. Both drivers below use the independent experiment 19 baseline. Values above 1 mean faster compilation.

| Input | Per-site `bucket` | Shared `expand` | Shared instruction change |
| --- | ---: | ---: | ---: |
| Bootstrap | 1.32× / 1.06× | 1.03× / 1.03× | −7.38% |
| Bulma | 1.21× / 1.02× | 1.04× / 1.03× | −5.17% |
| Font Awesome | 0.93× / 1.08× | 1.00× / 1.00× | −0.44% |
| Four variables, no extra blocks | 1.24× / 1.30× | 1.24× / 1.25× | −25.94% |
| 64 blocks, inner accumulator | 8.14× / 8.57× | 6.49× / 6.53× | −89.89% |
| 64 blocks, outer accumulator | — | 9.14× / 8.99× | −92.99% |
| 64 blocks, new unrelated local each iteration | 3.45× / 3.64× | 3.40× / 3.99× | −77.51% |
| 33 entries, 8 blocks | 1.18× / 1.33× | 1.92× / 2.06× | −60.02% |
| 64 entries, 8 blocks | — | 1.87× / 2.03× | −59.09% |
| 65 entries, 8 blocks | — | 1.32× / 1.24× | −29.42% |

Dashes mark missing independent comparisons. The [second benchmark](../../tools/directory_bench.py) places the accumulator beside the four outer bindings to isolate write distance. On that case enabling writes saved **58.49%** of instructions relative to `lazy`. Publishing bindings alone saved just 0.09%. On the frameworks the corresponding savings from enabling writes and publishing bindings together were only 1.47% and 1.07%. Raising the width limit had no measurable instruction benefit on either framework.

[CPU 9](directory.json) and [CPU 5](directory-confirm.json) label independent comparisons `vs_index` and direct comparisons with the first driver `vs_bucket`. Other rows use `lazy` in the same binary. A separate paired comparison can give a different ratio on this busy machine.

## Depth sweep

[The sweep](../../tools/binding_depth.py) varies only the number of nested `@if true` blocks, each with its own unrelated local. The same 2,048-iteration loop reads four outer variables and updates an outer sum. Each measurement includes parsing the SCSS, setting up frames, running the loop and emitting a small summary. Depth zero still has a mixin and loop.

| Additional blocks | Shared vs experiment 19, CPU 9 / 5 | User instructions |
| ---: | ---: | ---: |
| 0 | 1.05× / 1.29× | −25.94% |
| 1 | 1.33× / 1.38× | −36.55% |
| 2 | 1.62× / 1.55× | −44.47% |
| 4 | 1.98× / 1.77× | −55.93% |
| 8 | 2.43× / 2.64× | −68.32% |
| 16 | 4.30× / 3.67× | −79.58% |
| 32 | 5.19× / 7.21× | −87.87% |
| 64 | 9.09× / 10.46× | −92.99% |
| 128 | **16.30× / 16.68×** | −95.77% |

[Ascending depth on CPU 9](depth.json) and [descending depth on CPU 5](depth-confirm.json) give a useful boundary. Only 128 extra blocks consistently exceeded 10×. The separate 64-block measurement above stayed below 10× on both CPUs. Real framework chains are shorter, and only part of a compile performs lexical lookup.

## Processes and memory

One-compile elapsed times include startup. The CPU check sums child user and system time for an entire process doing two compiles. Each comparison uses six launches per engine, alternating order. The stock column includes earlier optimizations.

| Shared directory | One compile vs experiment 19, elapsed | Two compiles vs experiment 19, CPU | Two compiles vs stock sasso, CPU |
| --- | ---: | ---: | ---: |
| Bootstrap | 1.06× / 1.07× | 1.07× / 1.05× | 2.11× / 1.99× |
| Bulma | 1.01× / 1.12× | 1.05× / 1.02× | 2.96× / 3.28× |
| 64 blocks, inner accumulator | 2.95× / 2.80× | 3.78× / 4.65× | 4.06× / 4.45× |
| 64 blocks, outer accumulator | 3.90× / 2.76× | 4.88× / 5.22× | 5.17× / 5.28× |

Peak RSS stayed near 24.5 MiB on Bootstrap and 46.8 MiB on Bulma. The harness reads Linux VmHWM from three additional processes per engine when output exceeds the 4 KiB pipe capacity. Smaller outputs leave the arrays empty. CPU time and wall time can both vary with other workload on the machine. The instruction deltas reproduced much more closely.

| Raw samples | Elapsed and RSS | CPU and elapsed |
| --- | --- | --- |
| Per-site cache | [CPU 9](binding-process-9.json), [CPU 5](binding-process-5.json) | [CPU 9](binding-cpu-9.json), [CPU 5](binding-cpu-5.json) |
| Shared directory | [CPU 9](directory-process-9.json), [CPU 5](directory-process-5.json) | [CPU 9](directory-cpu-9.json), [CPU 5](directory-cpu-5.json) |

## Correctness and limits

- All nine modes matched experiment 19's CSS and success status across [13,841 pinned UTF-8 SCSS cases](binding-spec.json), each in expanded and compressed styles. Each style had 10,724 successes and 3,117 errors. The harness compares library output and stderr with the previous driver. It does not score fixture expectations or apply suite-specific CLI flags.
- The 72 differences were stack overflow diagnostics on the same four deeply nested inputs in all nine modes and both styles. The byte-based guard stays enabled. Changes in frame size affect reported positions. [Dart Sass 1.104.1](binding-overflow.json) reported three syntax errors and one stack-size error there. The previous driver already differed from Dart Sass.
- On 74 benchmark and [guard inputs](../../bindings/guards.scss), both styles matched stock CSS and stderr. The [stock CSS comparison](../../tools/storage_bench.py) against Dart Sass 1.104.1 retains two earlier adjustments for compressed Bootstrap banner indentation and a missing empty custom property in `output_guards`. All new inputs matched without adjustments. The guards exercise recursive defaults, module forwarding, live assignments, nested loops and `@content`.
- [42 additional checks](binding-stress.json) cross seven widths, two depths and three names, including two that collide in both schemes. The [generator](../../tools/binding_stress.py) checks scope restoration, shadowing, global writes and variable existence. These and the nine sweep depths agreed with the pinned oracle in both styles.
- Both drivers passed 234 unit tests with one ignored. Checks include callbacks, warnings, error positions, source maps and nested compilation. The existing [duplicate hue argument discrepancy](../intrinsic/README.md#correctness) is unchanged.

**Decision.** The shared directory is worth further testing for frequent writes to outer locals. For repeated reads alone, the per-site version was faster in the 64-block comparison. The current evidence does not justify claiming a 10× framework improvement. A useful next measurement would separate binding and frame setup costs from the remaining expression and CSS work on actual framework compiles.

## Reproduce

Measured 2026-12-19 on a shared AMD Ryzen AI MAX+ 395 running x86-64 Linux. Use GNU Make 4.3+, GNU patch, Python 3.12+, Node, npm, Rust 1.100.1 and a sibling sasso checkout containing the revision linked above, or set `SASSO_DIR`. The spec target fetches the pinned suite under `build/`. Adjust CPU IDs for your machine. The in-process runs use three calibrated ABBA rounds per comparison, six samples per side. Linux perf measures `instructions:u` separately by subtracting a shorter run. Keep measurement jobs serial because perf shares a file. Omit `RUNTIME_PERF=1` where unavailable.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j3 directory build/binding-profile
make -j2 test-bindings-units test-directory-units
make test-directory test-binding-stress test-binding-depth
make -j3 test-bindings-spec
for target in bench-bindings process-bindings cpu-bindings bench-directory process-directory cpu-directory bench-binding-depth; do
  RUNTIME_PERF=1 make "$target" BENCH_ARGS="--cpu 9 --rounds 3"
  BINDING_CONFIRM=1 RUNTIME_PERF=1 make "$target" BENCH_ARGS="--cpu 5 --rounds 3"
done
```
