# Experiment 46 · How far can evaluator work take us?

**A 10× faster evaluator would put Bootstrap at about 7.6× stock for the full compile.** Bulma could reach the same 10× end-to-end target with an evaluator roughly 2.6–3.2× faster than today's, assuming everything else stays fixed. These projections use sampled user cycles. The measured whole-compile ratios are **2.31–2.34×** and **4.80–5.19×** respectively.

[Download the interactive profile](model.html) and open it locally. Switch workloads, CPUs and events, then change the speed of any phase. The tables below the model show allocation requests, selector work and Sass calls. The file includes all the data it needs.

## What changed since the last profile?

We repeated the [experiment 38 profile](../profile38/README.md) with the [experiment 37](../tailguard/README.md) and [experiment 45](../prune/README.md) compilers alongside [stock sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). This experiment adds measurement tools only. Each pair below shows logical CPUs 9 and 5, in that order. Ratios use medians for expanded CSS. Higher ratios mean less work in experiment 45.

| Workload | Stock / 45 cycles | Stock / 45 elapsed time | Stock / 45 instructions | Instructions saved vs 37 | 10× evaluator model vs stock, cycles |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bootstrap 5.3.8 | 2.31 / 2.34 | 2.30 / 2.44 | 3.08 / 3.08 | 10.48% / 10.48% | 7.59 / 7.72 |
| Bulma 1.0.4 | 4.80 / 5.19 | 4.82 / 4.99 | 6.20 / 6.20 | 7.83% / 7.83% | 15.26 / 17.15 |
| Font Awesome 6.7.2 | 1.31 / 1.19 | 1.25 / 1.12 | 1.14 / 1.14 | 9.61% / 9.59% | 3.07 / 2.76 |
| Large stylesheet | 1.13 / 1.28 | 1.24 / 1.33 | 1.12 / 1.12 | 2.93% / 2.93% | 3.36 / 5.23 |
| Heavy extension | 1.76 / 1.86 | 1.78 / 1.90 | 1.76 / 1.76 | 37.67% / 37.69% | 9.69 / 11.55 |
| Outer writes | 11.29 / 10.73 | 11.58 / 10.71 | 14.84 / 14.84 | −0.60% / −0.56% | 82.79 / 81.02 |

The outer-write control already exceeds 10×. It spends about three quarters of its cycles on expressions and has very little output. Real frameworks distribute costs across many phases. On this busy host Bootstrap's change in cycles relative to experiment 37 ranged from a 0.62% to an 11.71% reduction. Instruction counts were more stable.

## Where the cycles went

These are exclusive percentages of samples rooted in compile, assigned to the nearest marked phase. The evaluator includes the six rows from expressions through extension.

| Phase | Bootstrap 9 | Bootstrap 5 | Bulma 9 | Bulma 5 |
| --- | ---: | ---: | ---: | ---: |
| Parse and validate | 12.87 | 13.37 | 9.25 | 9.95 |
| Expressions | 26.73 | 27.21 | 11.78 | 13.02 |
| Builtins | 4.45 | 4.40 | 6.09 | 6.15 |
| Functions, mixins, arguments and bindings | 10.09 | 10.17 | 14.90 | 15.11 |
| Statements, modules and declarations | 15.87 | 14.89 | 21.91 | 20.63 |
| Style rules | 6.82 | 7.31 | 8.35 | 8.74 |
| Extension | 13.34 | 13.51 | 13.14 | 13.85 |
| Emit CSS | 5.12 | 4.81 | 7.74 | 6.76 |
| Pipeline | 4.71 | 4.33 | 6.83 | 5.79 |

For stock/current cycle ratio `r`, evaluator share `p` and hypothetical evaluator speedup `f`, the full ratio becomes `r / (1 − p + p/f)`. Bootstrap needs another **76.6–76.9%** cut in total cycles to reach 10×. Even eliminating evaluator cost altogether gives only **10.17–10.38×** in this model. The narrow margin makes an exact required evaluator factor extremely sensitive to sampling error. Parsing, validation, emission and pipeline overhead deserve their own experiments. Bulma needs a **48.1–52.0%** cut.

The [Sass call counters](profile46-owners.json) explain all 31,790 fewer expression visits in Bootstrap. Visits attributed to `generate-utility` fell from 74,887 to 43,097. Its share of compile cycles in the [marked build](../../tools/profile46_focus.py) fell from 18.57–18.80% to 13.44–14.04%. Bulma still visits 134,407 expressions, with 30,781 attributed to `generate-color-palette`. That body accounts for 18.60–19.34% of cycles. Body shares include descendants until another marked body takes over, so adding these to phase shares would double-count work.

## Is repeated specificity calculation worth caching?

[Allocation requests](profile46-traffic.json) fell from 254,555 to 197,489 on Bootstrap and from 506,106 to 363,143 on Bulma. Extension alone went from 81,075 to 43,997 and from 203,408 to 110,535 respectively. These are requests reaching the scoped allocator. Peak memory and allocation time require separate measurements.

The [trim observer](../../tools/profile46_trim.py) counts equal candidates once per list to bound how much work a local cache could avoid. It leaves the existing cutoff at 100 entries intact. Both CSS styles produced the same [counts](profile46-trim.json).

| Workload | Specificity checks in trim | Distinct per list, summed | Superselector checks | Successful | Original equality checks |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bootstrap | 121 | 53 | 121 | 0 | 620 |
| Bulma | 8,055 | 422 | 7,266 | 0 | 74 |
| Heavy extension | 3,304 | 640 | 3,304 | 0 | 22,712 |
| Three axes | 16,224 | 648 | 16,224 | 0 | 0 |
| Extension guards | 7 | 5 | 7 | 2 | 42 |

The [detailed observer](../../tools/profile46_extend.py) attributes work to the innermost of 17 marked functions inside extension. Its denominator below is the **entire compile**. Specificity here includes callers outside trimming, for example 9,329 total calls on Bulma. Counts in the last column cover the superselector function and its unmarked callees.

| Workload | Specificity cycles | Superselector cycles | Other trim cycles | Superselector allocations |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap | 0.02–0.03% | 0.05–0.06% | 0.06–0.08% | 461 |
| Bulma | 0.59–0.60% | 1.44–1.51% | 0.22–0.25% | 25,031 |
| Heavy extension | 2.00–2.45% | 8.33–8.46% | 5.65–6.06% | 11,782 |

Even perfect reuse of the 7,633 repeated checks would save less than the roughly 0.6% of Bulma cycles spent on all specificity calculations. A cache would also have a lookup cost. The larger opportunity in trimming is that [`complex_is_superselector`](https://github.com/momiji-rs/sasso/blob/e7d331a41739d2db008e5f58fa3f92bb03ccae2a/core/src/selector/mod.rs) calls `to_dart` on both inputs and clones their compounds and combinators. A useful bounded test would compare borrowed components with the current conversion. Preserve leading and trailing combinator handling and keep the guard cases where coverage really does remove selectors.

For a broader improvement, prioritize expression evaluation in Bootstrap and split Bulma's statement and module handling. A 2× improvement across these respective phases would save about 13–14% and 10–11% of current compile cycles. Even eliminating all superselector work would save only about 1.5% on Bulma.

## Checks and limits

Measured 2026-12-19 on a shared AMD Ryzen AI MAX+ 395, x86-64 Linux, Rust 1.100.1. The host was heavily loaded. The [harness](../../tools/hotspots.py) interleaves stock, both ordinary builds and their frame-pointer builds over eight passes, with reversed case and sampling order on CPU 5. Timed compilers use the scoped allocator and `-O -Cpanic=abort -Ccodegen-units=1`. The process reads the entry file once. Warmed timings cover parsing through emission, including imports. Perf user counters also cover startup and one warmup compile.

* Linux perf sampled every 180,001 user cycles or instructions. The 48 main captures had 482,522 samples rooted in compile, the 16 Sass body captures 222,680 and the 12 extension captures 175,621. Every capture retained at least 96.3% of samples.
* Stack instrumentation increased experiment 45's framework instructions by 3.25–3.32%. Cycles changed by −13.14% to +5.70%. Adding Sass markers changed framework cycles by −7.74% to +12.55% and extension boundaries by −3.16% to +1.20% relative to the stack build. Interpret small shares as estimates.
* Six ordinary, stack and allocator builds matched stock CSS and stderr on **183 inputs in both styles**. The [Dart Sass 1.104.1 CSS check](../../tools/storage_bench.py) keeps the existing adjustments for Bootstrap's compressed banner and an empty custom property. This sample does not revisit [experiment 45's stack-overflow differences](../prune/README.md).
* The previous profile's 12 allocation and call records and six named expression records reproduced exactly. Extension subgroups reconcile to the phase totals for requests, bytes, reallocations and copied bytes in both styles. Separate probes check CSS and diagnostics on the cases they instrument.

## Reproduce

Run `python3 tools/profile46_report.py` offline to check the captures and regenerate the interactive file in memory for comparison. Fresh measurements require GNU Make 4.3+, patch, Python 3.12+, Rust 1.100.1, Node, npm, Linux perf with user counters and call chains, and the pinned revision in a sibling sasso checkout or `SASSO_DIR`. Choose two available logical CPUs. Run the timing targets serially and keep the full compile run first.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j8 test-profile46 test-profile46-trim build/profile38-after build/profile46-after build/profile46-extend-stack build/profile46-extend-meter
for target in bench-profile46 bench-profile46-focus bench-profile46-extend; do
  make "$target" BENCH_ARGS="--cpu 9 --rounds 4"
  HOTSPOTS_CONFIRM=1 make "$target" BENCH_ARGS="--cpu 5 --rounds 4"
done
python3 tools/profile46_report.py build --write
```

| Raw samples | CPU 9 | CPU 5 |
| --- | --- | --- |
| Full compiles | [time and counters](profile46-time-9.json) | [time and counters](profile46-time-5.json) |
| Phase samples | [stacks](profile46-stacks-9.json) | [stacks](profile46-stacks-5.json) |
| Sass bodies | [marked](profile46-focus-9.json) | [marked](profile46-focus-5.json) |
| Extension | [detail](profile46-extend-9.json) | [detail](profile46-extend-5.json) |
