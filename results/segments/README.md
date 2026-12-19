# Experiment 39 · Sharing immutable selector sequences

**Keep the `thin` layout for the next experiment.** Sharing two levels of selector data cut full-compile user instructions by **3.55% on Bulma**, **1.53% on Bootstrap** and **26.78% on the heavy extension workload** relative to [experiment 37](../tailguard/README.md). It also reduced peak RSS by 3.23 MiB, 1.17 MiB and 3.89 MiB respectively. A workload that parses selectors without cloning them paid 1.28% extra instructions.

[Experiment 38](../profile38/README.md) attributed 161,922 Bulma allocation requests to applying extensions and combining selectors. This experiment changes ownership of the selector data that passes through those routines. Timings include the rest of the compiler.

## What is shared?

In `.outer > button.primary:hover`, the second compound holds a sequence of three simple selectors. The full complex selector holds a sequence of two components. Copying the outer vector previously copied the nested vectors and their strings. The [implementation](../../segments/segment.rs) exposes completed sequences through immutable slices. The [generator](../../tools/segments_source.py) keeps mutable builders as vectors until construction finishes. Equality, hashing, iteration and debugging use the contents. Combinator vectors, trailing combinators, extension order, line breaks and work budgets keep their prior representation or behavior.

| Layout | Simple selectors per compound | Components per complex |
| --- | --- | --- |
| `owned` | `Vec<Simple>` | `Vec<ComplexComponent>` |
| `atoms` | `Rc<[Simple]>` | Owned vector |
| `parts` | Owned vector | `Rc<[ComplexComponent]>` |
| `both` | `Rc<[Simple]>` | `Rc<[ComplexComponent]>` |
| `thin` | `Rc<Vec<Simple>>` | `Rc<Vec<ComplexComponent>>` |

The thin handle occupies one machine word and retains the vector's buffer and capacity. Converting a vector to an `Rc` slice uses a two-word handle and moves the elements to shared storage. Both representations add reference counting. No global interning or cross-compile cache is involved.

### Clone counts

An untimed observer tracks construction, cloning and dropping a clone before a read. A read includes iteration, a slice access, comparison, hashing, formatting or cloning again. A read can still produce a discarded intermediate result. These counts cover the two sequence fields throughout a compile. The explicit copy into a mutable unification buffer falls outside the clone counter.

| Expanded input | Simple list clones, owned | Dropped unread | Simple list clones, thin | Component list clones in either layout | Component copies dropped unread |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bootstrap | 11,196 | 1,960 | 4,863 | 4,277 | 56 |
| Bulma | 30,658 | 5,529 | 22,595 | 6,690 | 729 |
| Heavy extension | 37,901 | 3,326 | 19,185 | 14,480 | 42 |
| [Ancestor weaving](../../segments/weave.scss) | 76,575 | 17,458 | 61,323 | 7,003 | 96 |
| [Parse only](../../segments/parse.scss) | 0 | 0 | 0 | 0 | 0 |

Sharing the component list avoids cloning its child sequences. The remaining clones in `thin` copy handles. For example, the 22,595 Bulma simple list clones include 4,748 handles dropped unread. The histograms agree across CSS styles. [Counts by length and allocation traffic](segments-counts.json)

## Full compilation results

The five-way comparison uses experiment 37's unchanged `stream` binary as the reference. Negative changes mean fewer user instructions. Percentages below are rounded from CPU 9. The other CPU reproduced each reduction within 0.01 percentage points.

| Input | `atoms` | `parts` | `both` | `thin` |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap 5.3.8 | −1.10% | −0.90% | −1.31% | −1.53% |
| Bulma 1.0.4 | −3.11% | −0.86% | −3.26% | −3.55% |
| Heavy extension | −21.81% | −13.51% | −25.07% | −26.78% |
| Ancestor weaving | −26.83% | −5.91% | −27.75% | −29.48% |
| Parse only | +2.05% | +0.65% | +2.66% | +1.28% |

The parse control constructs 1,536 simple lists and 512 component lists with zero clones. Converting all 2,048 vectors to shared storage adds exactly 2,048 allocation requests. The large stylesheet creates none of these sequences. Its allocation counts and requested bytes stayed unchanged. Instruction changes on Font Awesome 6.7.2 and the large stylesheet were below 0.01%.

| Input | `@extend` allocations, owned → thin | Total allocations, change | Total requested bytes, change | Peak RSS in MiB, owned → thin |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap | 81,075 → 54,288 | −10.35% | −6.68% | 24.17 → 23.00 |
| Bulma | 203,408 → 121,344 | −16.13% | −8.34% | 44.12 → 40.89 |
| Heavy extension | 181,360 → 85,711 | −50.70% | −38.24% | 15.68 → 11.79 |
| Ancestor weaving | 314,799 → 147,544 | −51.38% | −38.10% | 20.15 → 14.61 |
| Parse only | 0 → 0 | +8.84% | +1.27% | 6.59 → 6.46 |

The allocator counts requests inside the scoped allocator. [Peak RSS](segments-memory.json) is the median Linux VmHWM of five fresh processes per layout and input on CPU 9. A small RSS difference on the parse control is within the variability of process measurements.

### Timing and the 10× target

Ratios are medians of adjacent reference time divided by candidate time. Larger is faster. Each pair of numbers shows CPU 9 / CPU 5. The last column uses a separate comparison with [stock sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a), including the earlier experiments.

| Expanded input | Wall vs experiment 37 | Faster pairs | User cycles vs experiment 37 | Wall vs stock |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap | 1.012 / 1.041 | 15/24 | 1.005 / 1.040 | 2.191 / 2.182 |
| Bulma | 1.020 / 1.112 | 17/24 | 1.027 / 1.046 | 4.571 / 4.500 |
| Heavy extension | 1.371 / 1.328 | 23/24 | 1.358 / 1.323 | 1.426 / 1.365 |

The improvement is strongest on extension-heavy input. Both frameworks remain below the 10× goal. The same comparison against experiment 37 used fewer instructions in all 72 pairs. CPU cycles fell in 15/24 Bootstrap pairs, 18/24 Bulma pairs and all heavy extension pairs.

The shared host was heavily loaded. In the shorter five-way runs, the Font Awesome wall ratio varied from 0.958 to 1.378 with effectively unchanged instructions. Compressed Bootstrap used 1.53% fewer instructions but had wall ratios of 0.900 and 0.990. Compressed Bulma used 3.55% fewer instructions with wall ratios of 1.060 and 1.071. Treat those wall ratios as noisy observations.

### Correctness and a debug-only issue

* All four variants matched experiment 37 and stock CSS and stderr on 160 inputs in both styles. The live Dart Sass 1.104.1 CSS comparison retains [two prior adjustments](../../tools/storage_bench.py) for Bootstrap's compressed banner and an empty custom property. The [new fixtures](../../segments/guards.scss) need no adjustments.
* [Ordinary](segments-spec.json) and [timing](segments-timed-spec.json) builds matched experiment 37 on 13,841 UTF-8 SCSS cases per variant and style, including 10,724 successes and 3,117 errors. This differential preserves inherited differences from Dart Sass. Each variant passed 257 Rust tests with one ignored, including [structural equality, hashing and unification checks](../../segments/checks.rs).
* The [matrix](../../tools/segments_maps.py) crosses six selector shapes, three target types, two registration orders and two extender contexts. Both styles matched Dart Sass's CSS and VLQ mappings across 72 combinations and three other fixtures. All five map drivers agreed on full source map JSON and diagnostics. The [late extension error](../../lists/late-error.scss) matched Dart Sass's message and start location. [Digests and error capture](segments-maps.json)
* In the first debug map drivers the late-error input printed both errors and then terminated abnormally during teardown. This reproduced with the previous owned layout. The pinned selector verifier retains rendered keys and cloned selectors in thread-local tables beyond the scoped allocator's reset. The [map driver generator](../../tools/segments_mapped_source.py) now drops both tables before leaving the arena, keeping assertions enabled for each compilation. The five rebuilt drivers exited normally. This cleanup is local to the experimental debug map drivers. The original sasso repository is unchanged. The timed binaries have these debug assertions compiled out.

### Reproduce

Measured 2026-12-19 on a shared AMD Ryzen AI MAX+ 395 under x86-64 Linux using Rust 1.100.1. Timed binaries use the scoped allocator and `-O -Cpanic=abort -Ccodegen-units=1`. Each process reads the entry point once. Each compile parses, imports, evaluates and emits CSS with fresh evaluator state.

* [Five-way runs](../../tools/segments_bench.py) alternate layout order for ten passes. CPU 5 reverses input order and starts with the opposite layout order. The harness calibrates one batch size per input and CPU. The report uses ratios of medians here. Separate untimed binaries measure clone histograms and allocator traffic.
* [Longer pairs](../../tools/segments_pairs.py) alternate two commands. There are 12 pairs per CPU with eight warmed compiles per process for the frameworks and 32 for heavy extension. The separate stock comparison has ten pairs per CPU with three, two and 16 warmed compiles for Bootstrap, Bulma and heavy extension. Each counter reading includes startup and one extra warmup compile and is divided by the total compile count. The internal timer covers only warmed compiles. Some checks and builds overlapped the five-way runs.

Run `python3 tools/segments_report.py` to verify the published samples. New captures need GNU Make 4.3+, patch, Python 3.12+, Rust 1.100.1, Node, npm, Linux perf with user counters and a sibling sasso checkout containing the pin or `SASSO_DIR`. Choose available CPUs and run the benchmarks serially.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j6 test-segments test-segments-units test-segments-spec test-segments-timed-spec
make -j4 test-segments-maps
make bench-segments BENCH_ARGS="--cpu 9 --rounds 5"
SEGMENTS_CONFIRM=1 make bench-segments BENCH_ARGS="--cpu 5 --rounds 5"
make bench-segments-memory BENCH_ARGS="--cpu 9 --rounds 5"
make bench-segments-pairs BENCH_ARGS="--cpu 9 --rounds 6"
SEGMENTS_CONFIRM=1 make bench-segments-pairs BENCH_ARGS="--cpu 5 --rounds 6"
make bench-segments-stock BENCH_ARGS="--cpu 9 --rounds 5"
SEGMENTS_CONFIRM=1 make bench-segments-stock BENCH_ARGS="--cpu 5 --rounds 5"
python3 tools/segments_report.py build
```

| Raw samples | CPU 9 | CPU 5 |
| --- | --- | --- |
| Five layouts | [main](segments-time.json) | [reverse](segments-time-confirm.json) |
| Longer pairs | [main](segments-pairs.json) | [reverse](segments-pairs-confirm.json) |
| Stock | [main](segments-stock.json) | [reverse](segments-stock-confirm.json) |
