# Experiment 49 · Who copies Bulma’s map entries?

The [experiment 48 cold build](../reads/README.md) clones 44,535 string values inside builtins while compiling Bulma 1.0.4. **37,677 of them come from 1,509 calls to `map.set`.** Reusing a local map removed 28,794 of those string clones and saved 1.83% of the instructions for an expanded compile.

[Open the interactive comparison locally](callcost.html) to change the workload, logical CPU or batch length. The tables below the timings show per-compile costs and the operations responsible for each clone.

## Following the copies

The [observer](../../callcost/observer.rs) counts explicit `Value::clone` calls by type. Each clone belongs to the innermost marked phase and, within builtins, the current global function, module wrapper or module body. Nested calls restore the previous label. A wrapper counts work around the body, including the new direct insertions. A string clone increments a reference count. Moves and individual field clones are outside this count.

| Bulma, expanded | Cold | Move | Reuse |
| --- | ---: | ---: | ---: |
| String clones in map.set, including wrapper | 37,677 | 35,163 | 8,883 |
| String clones in global hsl | 4,096 | 4,096 | 4,096 |
| String clones in the map.merge wrapper | 2,652 | 2,652 | 2,652 |
| String clones in global hsla | 110 | 110 | 110 |
| Builtin string clones | 44,535 | 42,021 | 15,741 |
| Builtin clones of all types | 59,331 | 56,397 | 25,707 |
| Value clones in the full compile | 190,549 | 187,615 | 156,925 |
| Bytes requested by builtins | 2,995,922 | 2,995,922 | 1,820,522 |
| Bytes requested in the full compile | 31,111,014 | 31,111,014 | 29,935,614 |

**Move** consumes the three evaluated positional arguments to a resolved `sass:map.set` call with a real map. A single [insert](../../callcost/insert.rs) handles both replacement and insertion, keeping the original spelling of an equal key. The old path first looked up a child even for a leaf update and then searched again during insertion. Moving the arguments saves 2,934 value clones but leaves allocation totals unchanged. When the caller still holds the map, copy-on-write duplicates its entries.

**Reuse** additionally recognizes [ordinary local assignments](../../callcost/update.rs) shaped like `$m: map.set($m, $key, $value)`. The target travels only to the outer call. All arguments finish before the evaluator checks the innermost local binding. The map must still have the same storage, exactly two strong owners (argument and binding) and no weak handles. Dropping the argument leaves a single owner. The evaluator updates the local map and returns a handle for the normal assignment. An alias or a value that contains the previous map keeps copy-on-write active. Both variants leave source maps, keyword arguments, splats, nested key paths and empty lists on the general path.

Bulma reused **1,047** local maps and moved **420** other updates. The remaining 42 calls used the general path. Allocation requests fell by 2,031, while growing the reused vectors added 47,040 bytes copied during reallocation. The [separate allocator and clone captures](callcost-counts.json) report cumulative requests, which do not measure peak memory.

## Why did 420 updates miss?

The [ownership probe](callcost-owners.json) found a weak handle in all 420 cases. A weak handle keeps an identity for a cache, but does not own the entries. The [untimed follow-up](../../tools/callcost_detach.py) keeps the binding identity and strong ownership checks. It lets the existing `Rc::make_mut` detach weak handles on insert. Cached lookups can then see that the map changed.

[This probe](callcost-detach.json) reused storage in 1,467 calls. Builtin string clones fell to **6,921**, including just 63 in the general `map.set` body. The probe matched stock CSS and stderr for 188 inputs in both styles after removing counter lines. These include [repeated lookups](../../callcost/lookups.scss) before and after replacing a key. All five writes in that fixture exercised detachment. This variant still needs the full SCSS suite and independent timing. A useful next test would compare it with the conservative version while measuring how often caches have to rebuild.

## Full compiles

| Short batches | Instructions saved by move | Instructions saved by reuse | Reuse cycles, CPU 9 / 5 | Reuse elapsed, CPU 9 / 5 |
| --- | ---: | ---: | ---: | ---: |
| Bulma | 0.94% | 1.83% | 1.076× / 1.004× | 1.050× / 1.056× |
| Bulma compressed | 0.95% | 1.83% | 1.024× / 1.034× | 1.019× / 1.023× |
| Bootstrap | ≈0% | −0.05% | 1.000× / 0.983× | 1.033× / 0.943× |
| Bootstrap compressed | ≈0% | −0.05% | 1.015× / 1.000× | 1.042× / 1.003× |
| Font Awesome | ≈0% | −0.02% | 1.026× / 1.056× | 0.896× / 0.990× |
| Large stylesheet | ≈0% | ≈0% | 0.978× / 0.968× | 0.995× / 1.021× |
| 512 local insertions | 20.12% | 77.11% | 5.006× / 5.432× | 5.427× / 6.553× |

Ratios are paired medians of cold divided by reuse. A value above 1 means the candidate used fewer cycles or less time. The [512-key workload](../../callcost/grow.scss) isolates a growing local map. Its allocation requests fell from 10,532,085 to 127,645 bytes. Each CPU recorded eight elapsed wins out of eight. A linear search for each new key still makes the sequence quadratic.

| Long batches, expanded | Reuse instructions saved | Reuse cycles, CPU 9 / 5 | Reuse elapsed, CPU 9 / 5 |
| --- | ---: | ---: | ---: |
| Bulma | 1.83% | 0.986× / 1.049× | 0.953× / 0.980× |
| Bootstrap | −0.05% | 1.030× / 1.009× | 1.009× / 1.011× |

**Keep cold as the reference.** Bulma's short batches improved on both CPUs, but both long batches took longer. The machine was busy and the unchanged workloads also showed large elapsed swings. Bootstrap 5.3.8 made no calls to this module member. Its global `map-merge` accounts for 4,351 of 5,811 builtin string clones. Against unmodified sasso, short expanded reuse runs measured 5.26× / 4.97× elapsed on Bulma and 2.46× / 2.72× on Bootstrap, including gains from earlier rounds. Neither framework reached 10×.

## Checks and measurement

Each run has eight paired passes alternating driver order. CPU 5 reverses workload order. The short batches compile each framework three times and the long batches twelve times per process. Elapsed timing covers warmed compiles from parsing through emission, including imports. Linux perf user counters include startup and one warmup compile. The entry file is read once per process. Separate executables collect counts.

* [Ordinary](callcost-spec.json) and [timed](callcost-timed-spec.json) builds matched cold across all 13,841 pinned UTF-8 SCSS inputs per variant and style, including 10,724 successes and 3,117 errors. Prior differences from Dart Sass remain.
* All three drivers matched stock CSS and stderr for 187 inputs in expanded and compressed styles. The Dart Sass 1.104.1 CSS comparison retains the previous adjustments for Bootstrap's compressed banner and an empty custom property. [Six source map cases](callcost-maps.json) matched CSS and VLQ mappings and the late missing-target check matched the error.
* Both variants passed 262 unit tests with one ignored each. The [alias fixture](../../callcost/aliases.scss) covers shared maps, snapshots embedded in new values, nested updates, equal keys with different quoting, a module alias, local shadowing, splats and guarded declarations.

## Reproduce

Run `python3 tools/callcost_report.py` to validate the committed results and replay the offline page. Fresh measurements use GNU Make 4.3+, patch, Python 3.12+, Rust 1.100.1, Node, npm, Linux perf with user counters and a sibling sasso checkout containing the pin or `SASSO_DIR`. Run the benchmarks serially on two available CPUs.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j8 test-callcost test-callcost-units test-callcost-maps test-callcost-owners test-callcost-detach
make test-callcost-spec
make test-callcost-timed-spec
make bench-callcost BENCH_ARGS="--cpu 9 --rounds 4"
CALLCOST_CONFIRM=1 make bench-callcost BENCH_ARGS="--cpu 5 --rounds 4"
CALLCOST_LONG=1 make bench-callcost BENCH_ARGS="--cpu 9 --rounds 4"
CALLCOST_LONG=1 CALLCOST_CONFIRM=1 make bench-callcost BENCH_ARGS="--cpu 5 --rounds 4"
python3 tools/callcost_report.py build --write
```
