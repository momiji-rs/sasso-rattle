# Experiment 17 · What does a Sass value actually cost to copy?

**On Bulma, 429,320 calls to `Value::clone` requested just 7,732 bytes.** The compiler already shares the expensive parts of most values. A more productive place to intervene was the construction of identical lists and maps inside a loop. Reusing their immutable results sped up a generated case **5.42–5.72×**. In Bulma it saved **2.08%** of retired user instructions. Framework timings remained noisy.

This experiment changes Rust data structures in disposable copies of [experiment 16](../extend/README.md)'s `direct` executable. The comparison includes the previous registration indexes and all earlier specializations. It measures the whole compiler. There is no new Rattle backend or cross-compilation cache.

## Allocation census

[An observer build](../../tools/storage_meter.py) counts requests made to the scoped allocator in one expanded compile per input. [The counters](../../storage/meter.rs) attribute each event to the innermost measured region. The clone region counts explicit calls, including recursive calls. The syntax tree itself has no general `Clone` implementation for statements or expressions. The parse region includes imported files.

| Reference input | Allocation calls | Requested MB | Parser calls to allocate | Value clones | Allocations inside clones | Bytes requested inside clones |
|---|---:|---:|---:|---:|---:|---:|
| Bootstrap 5.3.8 | 284,544 | 20.09 | 44,120 | 138,203 | 451 | 12,552 |
| Bulma 1.0.4 | 674,263 | 49.85 | 49,387 | 429,320 | 197 | 7,732 |
| Font Awesome Free 6.7.2 | 61,194 | 6.87 | 17,796 | 15,473 | 0 | 0 |
| Generated large sheet | 76,571 | 10.29 | 2,414 | 24,529 | 0 | 0 |

[Raw profiles](storage-profile.json) include all eight executables. Requested bytes sum allocation layouts, including fallback allocations when a resize moves a buffer. In-place resizes contribute a resize count only. This measures allocation traffic. It excludes stack copies, moves, reference-count operations and copies made without allocating. Peak resident memory is measured separately. The `compile` row is the remainder outside the other regions. `insert` covers `Map::insert` only.

## Representations

| Variant | Change | Value | Number | (String, Value) |
|---|---|---:|---:|---:|
| base | Experiment 16 | 40 B | 32 B | 64 B |
| pairs | Store sibling operands together | 40 B | 32 B | 64 B |
| narrow | Thin unit handles and shared payloads | 32 B | 24 B | 56 B |
| both | pairs + narrow | 32 B | 24 B | 56 B |
| freeze | Share constant collections within an AST node | 40 B | 32 B | 64 B |
| combined | both + freeze | 32 B | 24 B | 56 B |
| once | freeze + remember rejected nodes | 40 B | 32 B | 64 B |
| pool | combined + reuse dynamically generated units | 32 B | 24 B | 56 B |

Every variant retained 80-byte statements, 32-byte expressions, 24-byte templates, 64-byte call arguments and 32-byte lists on this target. These are inline Rust sizes, excluding pointed-to allocations.

- [Operand pairs](../../tools/storage_pairs.py) store each binary expression's two children in one boxed array. On 4,096 arithmetic declarations, 12,288 fewer parser allocations left the requested byte count unchanged. The reduction was only 520 calls on Bootstrap and 252 on Bulma.
- [Narrow values](../../tools/storage_source.py) replace a wide single-unit pointer with a thin handle to a shared string pointer. The parser interns the handle. Compound units become immutable shared objects and slash spellings use shared text. Constructing dynamic handles separately cost Bulma 19,124 extra allocations, despite saving 2.06 MB of requests.
- [Constant collections](../../storage/freeze.rs) use a single pointer-sized cell per list or map node. The first evaluation performs all ordinary checks, including duplicate key detection. Only a successful collection of at least four entries with purely literal scalar children can be reused. Variables, calls, interpolation, nested collections and arithmetic remain dynamic. The original list and map sharing and copy-on-write rules protect cached values. [A follow-up](../../tools/storage_once.py) stores a negative result too, at the cost of a box for a rejected collection.
- [Dynamic units](../../storage/pool.rs) get 16 slots per compilation. Every reuse requires exact unit text equality. Collisions replace the previous entry. Handles are allocated outside the arena and a scope guard restores the previous table for nested compiles. This variant uses the original `freeze` check.

## Full-compile measurements

The [driver](../../tools/storage_bench.py) compiles expanded CSS from an in-memory entry string with a fresh importer, including imported file reads, parsing, evaluation, extensions, CSS serialization and disposal. Each CPU ran three ABBA rounds of calibrated batches with a warm-up per process. Ratios divide reference median by candidate median, six samples per side. CPU 5 reverses variant order. Instruction changes use Linux `perf stat` user instructions with a shorter run subtracted to remove fixed costs. Wall time varied substantially on this shared machine. Small timing differences are inconclusive.

| Input | Variant vs base | CPU 9 | CPU 5 | Instructions on CPU 9 |
|---|---|---:|---:|---:|
| Bootstrap | narrow | 1.04× | 0.97× | −0.54% |
| Bootstrap | combined | 1.01× | 1.07× | −0.86% |
| Bulma | narrow | 1.06× | 1.06× | +0.87% |
| Bulma | freeze | 1.08× | 0.96× | −2.08% |
| Bulma | combined | 1.03× | 1.02× | −1.39% |
| Font Awesome | combined | 0.97× | 1.03× | +0.52% |
| Large | combined | 1.22× | 1.04× | +0.82% |
| Arithmetic declarations | pairs | 0.97× | 0.95× | −1.83% |
| Arithmetic declarations | both | 1.04× | 1.13× | −4.57% |
| Constant collections | freeze | 5.72× | 5.42× | −74.80% |
| Changing collections | freeze | 0.98× | 1.03× | +4.21% |
| Unit arithmetic | narrow | 0.91× | 1.28× | −0.05% |

[CPU 9 samples](storage.json) · [CPU 5 samples](storage-confirm.json)

The two collection inputs construct a 64-entry map and a 64-item list 1,024 times and read the last entry of each. When all entries were literal, requested bytes fell from 16.45 MB to 1.44 MB. When the final entries depended on the loop counter, the engine inspected both collections repeatedly and could reuse neither. Remembering the rejection saved some of that overhead. This comparison intentionally stresses the eligibility check at the last possible position.

## Two follow-ups

The [follow-up runner](../../tools/storage_follow.py) compares each mitigation with its parent, then compares the pooled version to experiment 16 on three inputs. The second run reverses input order. In every timing file `stock_us` denotes the left-hand reference for that row. The `total` label denotes base → pool.

| Input | Reference → candidate | CPU 9 | CPU 5 | Instructions on CPU 9 |
|---|---|---:|---:|---:|
| Constant collections | freeze → once | 0.89× | 0.99× | +0.07% |
| Changing collections | freeze → once | 1.03× | 1.12× | −2.52% |
| Bulma | combined → pool | 0.88× | 1.11× | −0.62% |
| Unit arithmetic | combined → pool | 1.02× | 1.22× | −1.20% |
| Bootstrap | base → pool | 1.22× | 1.14× | −0.87% |
| Bulma | base → pool | 0.93× | 0.80× | −2.00% |
| Unit arithmetic | base → pool | 1.06× | 0.95× | −1.54% |

[Follow-up on CPU 9](storage-follow.json) · [CPU 5](storage-follow-confirm.json)

Bulma's allocation count went from **674,263** in base to **689,809** in combined and **651,917** with the pool. Requested bytes fell from 49.85 MB to 45.59 MB overall. The two in-process comparisons with base both timed slower on Bulma. On this workload, choose the pool only if lowering peak memory justifies that tradeoff.

## Fresh processes and resident memory

The [process harness](../../tools/storage_process.py) alternates order for six fresh processes per mode. Each run includes startup, reading the entry, one compile, output to a null device and exit. Three additional processes per mode measure Linux peak RSS after compilation, while writing verified CSS to a small pipe. Each cell gives medians on CPUs 9 and 5. The follow-up reruns its own reference.

| Input | Comparison | Reference MiB | Candidate MiB | Speedup |
|---|---|---:|---:|---:|
| Bootstrap | base → pool | 25.80 / 25.85 | 25.21 / 25.14 | 0.99× / 1.00× |
| Bulma | base → pool | 54.32 / 54.23 | 50.04 / 50.20 | 1.04× / 0.85× |
| Font Awesome | base → pool | 11.51 / 11.44 | 11.40 / 11.40 | 1.04× / 1.01× |
| Constant collections | base → freeze | 20.61 / 20.70 | 6.32 / 6.33 | 3.02× / 3.18× |
| Changing collections | base → freeze | 20.60 / 20.68 | 20.69 / 20.71 | 0.83× / 0.94× |

[Initial CPU 9](storage-process-9.json) · [CPU 5](storage-process-5.json) · [Follow-up CPU 9](storage-follow-process-9.json) · [CPU 5](storage-follow-process-5.json)

**Recommendation.** Treat constant collection reuse as a targeted optimization. A check for invariance at parse time could remove repeated scans of dynamic children. The pair layout has little impact on frameworks. Narrow values with pooled units deserve consideration for memory-sensitive workloads. None of these changes demonstrates a general tenfold speedup.

## Correctness

- Eight binaries matched unmodified sasso CSS and diagnostics on 43 inputs in expanded and compressed styles. CSS comparisons against Dart Sass 1.104.1 on 2026-12-19 retain [the two previous adjustments](../output/README.md) for Bootstrap banner indentation and an empty dynamic custom property. All five new inputs matched Dart Sass directly. The [guard fixture](../../storage/guards.scss) exercises copy-on-write updates, interpolation, nested collections, slash spelling and unit cancellation.
- [The differential](../../tools/storage_spec.py) compared seven candidates with the experiment 16 driver on **13,841 UTF-8 SCSS entries** from [the pinned sass-spec checkout](https://github.com/sass/sass-spec/tree/b39c3276821a6dc3dd4a0f7e1f63c48cb15e269b). Per style, 10,724 inputs produced identical CSS and 3,117 remained errors. This checks default library results and stderr. It does not score fixture expectations, apply suite-specific CLI arguments, test indented entries or cover source maps.
- **Four deep-nesting entries changed overflow diagnostics.** The [40 differences](storage-spec.json) count each affected candidate and style. All still returned `Stack Overflow`. The stack guard measures bytes and its reported position can change with compiled frame size. For example, `issue_221262` moved from column 547 to 542 with narrow values and to 530 with the cache. Pairs alone had zero differences. The test rejects differences outside those four overflow cases. The guard was left intact.
- [Pinned Dart Sass JS observations](storage-overflow.json) on the same four strings, using [compileString](../../storage/overflow.cjs), returned syntax errors in three cases and a stack-size error in the fourth. The reference already differed from Dart Sass on these diagnostics.
- The combined compiler passed 228 unit tests with one ignored. Pool passed 229 with one ignored, including a test for exact matching, collisions, nested scopes and cleanup. All changes stay in the experiment repository.

## Reproduce

Measured 2026-12-19 on a shared AMD Ryzen AI MAX+ 395 running x86-64 Linux. Use GNU Make 4.3+, GNU patch, Python 3.12+, Node, npm, Rust 1.100.1 and a sibling checkout containing [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a) or set `SASSO_DIR`. The spec target fetches its fixed suite under `build/`. Adjust CPU IDs as needed. Keep timing jobs serial because perf shares a counter file. Omit `RUNTIME_PERF=1` if hardware counters are unavailable.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j3 storage-follow
make test-storage test-storage-units test-storage-pool-units
make -j3 profile-storage
make -j3 test-storage-spec
for target in bench-storage process-storage bench-storage-follow process-storage-follow; do
  RUNTIME_PERF=1 make "$target" BENCH_ARGS="--cpu 9 --rounds 3"
  STORAGE_CONFIRM=1 RUNTIME_PERF=1 make "$target" BENCH_ARGS="--cpu 5 --rounds 3"
done
```
