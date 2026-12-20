# Experiment 50 · Indexed writes to local Sass maps

**The 512-key input compiled 28.13–32.91× faster in long batches than the experiment 48 reference.** The 1,024-key input reached 53.59–54.53×. Bulma and Bootstrap made zero indexed writes. Retain the indexed prototype for map-heavy workloads and keep Cold as a control for framework experiments.

[Download the interactive comparison](writeidx.html) and open it locally. Select a workload, batch length, logical CPU and reference compiler. Choose **Detach** to isolate the contribution of the string index. **Stock** is available for short batches of the two frameworks and the 512- and 1,024-key insertion workloads.

## What the four builds do

* **Cold** is the [experiment 48 reference](../reads/README.md). A local assignment such as `$m: map.set($m, $key, $value)` retains the original map while evaluating the arguments. Copy-on-write duplicates the entry vector as it grows.
* **Reuse** is the [experiment 49 candidate](../callcost/README.md). Once all arguments have been evaluated, it checks the innermost local binding against the input map. The argument and that binding must be the only strong owners. It also requires zero weak handles.
* **Detach** drops the restriction on weak handles. The existing `Rc::make_mut` moves the vector when needed and invalidates weak references, including cached misses. A saved snapshot or a value containing the old map still requires copy-on-write.
* **Index** adds [indexed insertion](../../writeidx/insert.rs) to Detach. It shares the [read cache](../intrinsic/README.md) for string keys on maps with at least 64 entries. A lookup builds the table once prior scans amount to three times the current entry count. Quoted and unquoted strings compare by text. The vector remains the authority for order and spelling, so an overwrite changes only the value. Before insertion we release the index's own weak handle, update its positions and attach it to the resulting vector. Other weak handles still detach. Non-string keys use the ordinary equality checks.

The fast path applies to resolved three-positional-argument calls on actual maps. The first insertion into Sass `()`, nested key paths, splats and source map compilation take the general route. Both new builds share the evaluation order, scope and alias checks of Reuse.

## When the index pays

The [growth fixture](../../callcost/grow.scss) compiles a mixin that inserts numbered string keys and emits the size, first and last values. Two [derived inputs](../../tools/writeidx_bench.py) change only the loop bound. [Replacements](../../writeidx/replace.scss) build a 256-key map, then overwrite its entries twice in a permuted order. [Alternation](../../writeidx/alternate.scss) interleaves two independent maps of 256 entries each.

| Expanded compile | Calls | Indexed writes | Cold bytes | Detach bytes | Index bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| 128 insertions | 128 | 60 | 692,521 | 57,041 | 66,673 |
| 512 insertions | 512 | 444 | 10,532,085 | 127,645 | 175,709 |
| 1,024 insertions | 1,024 | 956 | 42,001,717 | 221,917 | 321,197 |
| 512 replacements after setup | 768 | 700 | 13,205,867 | 118,547 | 140,995 |
| Two alternating maps | 512 | 0 | 5,328,935 | 166,775 | 166,831 |
| Bulma | 1,509 | 0 | 31,111,014 | 29,676,894 | 29,676,894 |
| Bootstrap | 0 | 0 | 15,077,933 | 15,077,933 | 15,077,933 |

[Allocation counts](writeidx-counts.json) are cumulative requests across the full compile. They do not measure peak memory. On a growing map the index begins on write 69. The first 64 writes use the ordinary insertion paths. The next four scans make 262 comparisons, passing the threshold for a 68-entry map. A single cache cannot track alternating maps, so all 384 eligible writes in that test scan.

## Measured speedups

Each pair gives CPU 9 then CPU 5. Ratios are medians of paired reference costs divided by candidate costs. Above 1× means the candidate took less time or used fewer cycles. The final column isolates the index by comparing it to the same local update with weak handle detachment and a linear search.

| Short batches | Index instructions saved vs Cold | Index cycles vs Cold | Index elapsed vs Cold | Index elapsed vs Detach |
| --- | ---: | ---: | ---: | ---: |
| 128 insertions | 79.11% | 3.73× / 3.87× | 5.23× / 4.87× | 1.55× / 1.06× |
| 512 insertions | 95.55% | 20.86× / 20.77× | 27.45× / 30.40× | 4.67× / 5.19× |
| 1,024 insertions | 97.85% | 35.79× / 36.05× | 48.72× / 56.37× | 9.16× / 9.51× |
| Replacements | 92.69% | 12.36× / 12.45× | 17.16× / 15.18× | 2.50× / 2.57× |
| Alternation | 74.23% | 4.77× / 4.75× | 5.24× / 4.66× | 1.01× / 0.99× |
| Bulma | 1.99% | 1.02× / 1.02× | 1.00× / 1.15× | 1.00× / 1.10× |
| Bootstrap | −0.05% | 0.99× / 1.00× | 0.96× / 0.97× | 1.09× / 0.92× |

**What crosses 10×?** A complete compile of the 512- and 1,024-key growth inputs and the replacement workload does, compared with Cold. Against stock sasso 0.23.3, the 512-key short batches measured 33.37× / 35.91× and the 1,024-key batches 55.37× / 61.61×. These small stylesheets spend most of their time updating maps and emit very little CSS. For comparison, short batches of Bulma measured 4.87× / 5.66× against stock, Bootstrap 2.35× / 2.08×. Those ratios include all previous compiler changes.

| Long batches | Index cycles vs Cold | Index elapsed vs Cold | Index elapsed vs Detach |
| --- | ---: | ---: | ---: |
| 512 insertions | 24.51× / 25.98× | 28.13× / 32.91× | 4.84× / 4.83× |
| 1,024 insertions | 45.06× / 45.45× | 53.59× / 54.53× | 9.60× / 9.17× |
| Bulma | 1.02× / 1.04× | 1.04× / 1.05× | 0.98× / 1.12× |
| Bootstrap | 0.99× / 1.03× | 0.96× / 0.98× | 0.96× / 1.05× |

At 512 keys the median compile took 4.96 / 5.50 ms in Cold, 0.87 / 0.80 ms in Detach and 0.178 / 0.164 ms in Index. With 1,024 keys the corresponding times were 18.05 / 17.87 ms, 3.11 / 3.02 ms and 0.327 / 0.323 ms. Doubling the size roughly doubled indexed time over this interval. Both growth workloads used fewer cycles and less elapsed time than Cold in every paired pass, on both CPUs at both lengths.

## Frameworks and limits

Bulma 1.0.4's 1,509 calls include 1,467 updates where the argument and binding are the only strong owners. Detach handles 420 more updates than Reuse, bringing builtin string clones down from 44,535 in Cold and 15,741 in Reuse to 6,921. It saves 2.00% of instructions against Cold, compared with 1.83% for Reuse. Bulma never activates the large-map index. Bootstrap 5.3.8 makes no calls to this module member. Its builtin string copies are dominated by global `map-merge`, a separate path.

The single-map index is useful for sustained growth and replacement. Switching maps after every insertion prevents amortization. In that workload Index used about 2.2% more instructions than Detach. The extra table also costs 48,064 requested bytes at 512 keys and 99,280 at 1,024. Measure map size and switching frequency before increasing cache capacity.

For the next framework experiment, the [phase counts](writeidx-counts.json) attribute 30,909 Bulma string clones to mixin calls and 22,289 to function calls. Measure the number of argument values copied into local bindings and how many calls require a new scope. This can distinguish avoidable copying from the cost of entering and leaving a callable.

## Correctness and methodology

* Both [timed builds](writeidx-timed-spec.json) and the ordinary Detach build matched Cold on all 13,841 pinned UTF-8 SCSS cases in both styles. The baseline has 10,724 successes and 3,117 errors per style. The [ordinary Index build](writeidx-spec.json) moved the column of an existing stack overflow error on four deep inputs in both styles. Issue 221260 moved from 725 to 685, 221262 from 553 to 530, 221264 from 752 to 712 and 221292 from 552 to 529. [Dart Sass 1.104.1](writeidx-overflow.json) already differs on those cases. No other output or diagnostic changed.
* All four drivers matched stock CSS and stderr on 193 inputs in expanded and compressed styles. The comparison to Dart Sass retains the known adjustments to the compressed Bootstrap banner and an empty custom property. The [source map checks](writeidx-maps.json) matched CSS and VLQ mappings for eight files, including [mixed keys and snapshots](../../writeidx/index_guards.scss), and checked a late missing-target error. Both new variants passed 262 unit tests each, with one ignored.
* [32 additional generated inputs](../../tools/writeidx_sequences.py) interleave assignments, reads, deletions, snapshots, nested updates and overwrites near the indexing threshold. Both styles matched Dart Sass CSS and stock diagnostics. The [digests](writeidx-sequences.json) include the sources and both outputs.
* Every batch length uses eight paired passes with driver order alternating. CPU 5 reverses workload order. The short and long batches use 3 and 12 framework compiles, 8 and 24 compiles of the 512-key input, and 3 and 8 compiles of the 1,024-key input. Each process reads the entry file once. Elapsed time covers warmed compiles including imports. Linux perf user cycles and instructions include startup and one warmup. The host was busy during these runs. Small elapsed changes have low confidence, especially when the index never activates.

## Reproduce

Run `python3 tools/writeidx_report.py` to validate the captures and replay the interactive page offline. Fresh runs require GNU Make 4.3+, patch, Python 3.12+, Rust 1.100.1, Node, npm, Linux perf with user counters and a sibling sasso checkout containing the pinned commit or `SASSO_DIR`. Use two available CPUs and run benchmarks serially.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j8 test-writeidx test-writeidx-units test-writeidx-maps test-writeidx-sequences
make test-writeidx-spec
make test-writeidx-timed-spec
make bench-writeidx BENCH_ARGS="--cpu 9 --rounds 4"
WRITEIDX_CONFIRM=1 make bench-writeidx BENCH_ARGS="--cpu 5 --rounds 4"
WRITEIDX_LONG=1 make bench-writeidx BENCH_ARGS="--cpu 9 --rounds 4"
WRITEIDX_LONG=1 WRITEIDX_CONFIRM=1 make bench-writeidx BENCH_ARGS="--cpu 5 --rounds 4"
python3 tools/writeidx_report.py build --write
```
