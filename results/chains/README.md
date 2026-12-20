# Experiment 52 · Do map reuse and borrowed arguments add up?

**Yes for allocation traffic.** Bulma requested 2,590,046 fewer bytes per expanded compile (8.33%) and retired 3.43% fewer user instructions. Wall time varied by CPU and batch length. Restoring cached caller slots after a call helped a nested loop but saved just 0.09% more instructions on Bootstrap.

[Download the interactive report](chains.html) and open it locally. Choose Cold as the reference to measure the combined change. Choose Joined to isolate caller slot reuse. The expanded Bootstrap, Bulma and nested call workloads also have CPU profiles.

## Combining two changes

The [builder](../../tools/chains_source.py) checks that the two experiments changed separate compiler modules. **Cold** is the [experiment 48 reference](../reads/README.md). **Index** includes [local map reuse and indexed writes](../writeidx/README.md). **Views** borrows [helper arguments](../passargs/README.md) with direct module string reads disabled. **Joined** enables Index and Views together.

| Expanded Bulma 1.0.4 | Allocations | Requested bytes | User instructions saved vs Cold |
| --- | ---: | ---: | ---: |
| Cold | 329,754 | 31,111,014 | — |
| Index | 327,366 | 29,676,894 | 1.99% |
| Views | 322,517 | 29,955,088 | 1.44% |
| Joined | 320,129 | 28,520,968 | 3.43% |
| Resume | 320,129 | 28,520,968 | 3.63% |

The [untimed counters](chains-counts.json) show exactly additive savings in allocations, requested bytes, reallocations and bytes copied during growth on all eight workloads in both styles. These totals measure cumulative traffic. Peak memory was outside this test. Explicit whole-value clones on Bulma fell from 190,549 in [Cold](../passargs/passargs-counts.json) to 112,082 in Joined. Bulma benefits from map storage reuse even though its writes never need the large-map index.

The [combined fixture](../../chains/combined.scss) inserts 256 keys, keeps a snapshot, replaces one key and passes both maps to mixins. Joined reduced requests from 2,919,028 to 278,212 bytes and cut instructions by 80.98%. Bootstrap 5.3.8 made no `map.set` calls. Its allocation traffic stayed at 15,077,933 bytes and Joined used 0.04% more instructions.

## How much does a scope change cost?

In Bootstrap, 2,997 callable entries captured one frame each. Only 1,205 changed the origin file. The existing pool supplied all but 24 of 15,659 local scope pushes across the compile. A separate pool for scope chains ran empty nine times. That left little opportunity to save allocations by reusing more frames.

**Resume** adds a [generation counter](../../chains/epoch.rs) to Joined. Each callee gets a fresh generation. Returning restores the caller's generation so unchanged cache entries can locate a local variable again. Shadowing and bucket collisions overwrite or invalidate entries. Hits still check the name and bounds. The cache stores only indices and generations. When unique generations run out, further switches use the original invalidation logic and clear the directory on wraparound.

| Expanded workload | Direct local reads, Joined → Resume | Successful local searches | Local frames searched | Extra instructions saved |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap | 94,395 → 96,557 | 4,832 → 2,670 | 9,699 → 5,456 | 0.09% |
| Bulma | 52,510 → 54,599 | 5,147 → 3,058 | 13,603 → 9,289 | 0.20% |
| [Nested calls](../../chains/outer.scss) | 8,194 → 20,481 | 12,287 → 0 | 59,388 → 0 | 11.32% |

The nested loop repeatedly calls a function and reads four outer parameters through several nested scopes. In Bootstrap, 44.7% fewer successful local searches removed just 2,162 walks. Most reads already hit a local slot directly. Resume preserved Joined's allocation and clone counts throughout.

[CPU 9](chains-profile-9.json) and [CPU 5](chains-profile-5.json) sampled Joined every 180,001 user cycles with frame pointers and marked phase boundaries kept out of line. Each sample under compile belongs to its innermost marked phase. The three binding steps below exclude execution of the callable body.

| Expanded Bootstrap | CPU 9 samples | CPU 5 samples |
| --- | ---: | ---: |
| Enter callable | 137 | 122 |
| Bind arguments | 326 | 330 |
| Leave callable | 190 | 194 |
| Three steps combined | 653 (1.90%) | 646 (2.01%) |
| Expression evaluation | 8,858 (25.83%) | 8,590 (26.74%) |
| Total under compile | 34,288 | 32,125 |

The three steps account for 0.41–0.54% of Bulma samples and 8.71–9.26% in the nested loop. Sampling gives approximate shares. Lookups in the body can also contribute to expression evaluation.

## Elapsed time

Each cell gives median paired speedups on logical CPUs 9 and 5, in that order. Values above 1× mean faster. The first comparison divides Cold time by Joined time. The second divides Joined time by Resume time.

| Workload | Joined vs Cold | Resume vs Joined |
| --- | ---: | ---: |
| Bootstrap, short | 0.979× / 0.972× | 1.026× / 1.001× |
| Bootstrap, long | 1.081× / 0.912× | 0.974× / 1.014× |
| Bulma, short | 0.964× / 1.013× | 1.066× / 0.960× |
| Bulma, long | 0.997× / 1.061× | 1.021× / 1.004× |
| Combined fixture, short | 6.462× / 6.305× | 1.086× / 0.982× |
| Nested calls, short | 0.993× / 0.962× | 1.236× / 1.187× |
| Nested calls, long | 1.000× / 1.052× | 1.098× / 1.134× |

Against stock sasso 0.23.3, Joined reached **2.31× / 2.70× on Bootstrap** and **4.62× / 4.96× on Bulma** in short expanded batches. These include earlier compiler changes. Neither framework reached 10×. The 512-key map growth workload alone reached 27.08× / 32.12× against Cold.

**Use Joined as the next allocation baseline and keep Resume optional.** The framework timing results do not establish a consistent gain. Bootstrap's expression evaluator deserves a closer look. [Experiment 48](../reads/README.md) counted 6,022 short-circuit operations among 16,555 general binary evaluations. Measure which operands are variable reads and which results only need a truth test. Preserve the actual returned Sass value and the skipped right operand wherever required.

## Checks and method

* [Ordinary](chains-spec.json) and [timed](chains-timed-spec.json) Joined and Resume builds matched Cold on 13,841 pinned UTF-8 SCSS cases in each style, including 10,724 successes and 3,117 errors. Existing [deep recursion differences against Dart Sass](chains-overflow.json) remain. Each new build passed 262 unit tests with one ignored.
* All five drivers matched stock CSS and stderr on 198 inputs in both styles. The Dart Sass 1.104.1 CSS comparison retains the adjustments for Bootstrap's compressed banner and an empty custom property. The [source map check](chains-maps.json) covered CSS and VLQ mappings for eight files and a late missing-target error.
* [42 generated cases](chains-stress.json) exercise name collisions, shadowing, recursion, global writes and content blocks across seven frame widths and three recursion depths. Cold, Joined, Resume and a build with a generation limit of 16 matched stock in both styles. Stock CSS matched Dart Sass.
* Each CPU and batch length used eight paired passes, alternating driver order. CPU 5 reversed workload order and starting driver order. Framework batches compiled 3 or 12 times, nested calls 10 or 30 times. Elapsed time covers warm compilation including imports through emission. Perf user instructions and cycles include startup and one warmup. Instruction savings above use short batches on CPU 9. Counters, profiles and timings use separate binaries.

## Reproduce

Run `python3 tools/chains_report.py` to validate the captures and replay the offline report. Fresh runs require GNU Make 4.3+, patch, Python 3.12+, Rust 1.100.1, Node, npm, Linux perf with user counters and a sibling sasso checkout containing the pinned commit or `SASSO_DIR`. Run benchmarks serially on two available CPUs.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j8 test-chains test-chains-units test-chains-maps test-chains-stress
make test-chains-spec
make test-chains-timed-spec
make profile-chains BENCH_ARGS="--cpu 9"
make profile-chains BENCH_ARGS="--cpu 5"
make bench-chains BENCH_ARGS="--cpu 9 --rounds 4"
CHAINS_CONFIRM=1 make bench-chains BENCH_ARGS="--cpu 5 --rounds 4"
CHAINS_LONG=1 make bench-chains BENCH_ARGS="--cpu 9 --rounds 4"
CHAINS_LONG=1 CHAINS_CONFIRM=1 make bench-chains BENCH_ARGS="--cpu 5 --rounds 4"
python3 tools/chains_report.py build --write
```
