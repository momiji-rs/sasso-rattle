# Experiment 32 · Where the interpreter still spends time

**Bootstrap's `generate-utility` and Bulma's `generate-color-palette` are the best places to test a loop optimization.** Their interpreted bodies and unmarked descendants accounted for about 20% and 29% of user cycles respectively. Reaching 10× stock speed on Bootstrap would still require removing 76–77% of its current user cycles. Optimizing either body in isolation cannot close that gap.

[Download the interactive profile](model.html) and open it locally. Select a workload, CPU and event, then change the cost of each phase. The lower panel shows the nearest active Sass call for expression samples, ranks direct expression visits and shows the measured shares for selected bodies.

## Matched full compiles

The new baseline is [experiment 30](../pathmemo/README.md) with 32 cached numeric results per eligible closure. [Experiment 31](../dependencies/README.md) gained no new framework hits. The reference builds are [experiment 26](../dimensions/README.md), the later compiler in the [last profile](../hotspots/README.md), and [stock sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). Each ratio divides a reference median by the experiment 30 median. Pairs show CPU 9 / CPU 5.

| Expanded input | Wall vs stock | User cycles vs stock | Instructions vs stock | User cycles vs exp. 26 |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap 5.3.8 | 2.32 / 2.39 | 2.30 / 2.40 | 2.76 / 2.76 | 0.98 / 0.99 |
| Bulma 1.0.4 | 4.33 / 4.24 | 4.41 / 4.31 | 4.58 / 4.58 | 1.15 / 1.18 |
| Font Awesome 6.7.2 | 0.77 / 1.04 | 1.05 / 1.04 | 1.03 / 1.03 | 1.01 / 1.00 |
| Large stylesheet | 0.98 / 1.07 | 1.13 / 1.07 | 1.08 / 1.08 | 0.96 / 0.95 |
| Heavy `@extend` | 1.35 / 1.04 | 1.31 / 1.07 | 1.10 / 1.10 | 1.04 / 0.94 |
| Outer writes | 10.06 / 9.80 | 9.21 / 9.98 | 14.92 / 14.92 | 0.99 / 0.98 |

From experiment 26 to 30, user instructions fell 0.52% on Bootstrap and 14.56% on Bulma. Bootstrap's expression count stayed at 188,344. Bulma went from 341,989 to 240,705, with 69,181 of the 101,284 avoided visits attributed to `bulmaStringToNumber`. The two framework timings above are new measurements on a shared machine. Variation between runs is visible even on controls with nearly identical instruction counts.

## What would 10× require?

| Cost model for experiment 30 | Bootstrap | Bulma |
| --- | ---: | ---: |
| Further reduction in user cycles needed | 76.0–77.0% | 55.9–56.9% |
| Speed vs stock if expression evaluation were free | 3.28–3.48× | 5.44–5.55× |
| Speed vs stock if the entire evaluator ran 10× faster | 8.26–8.45× | 16.47–16.74× |
| Evaluator speedup needed if all other work stays fixed | 22.5–25.3× | 3.2–3.3× |

For stock-to-current cycle ratio `r`, current phase share `p` and phase speedup `s`, the model gives `r / (1 − p + p / s)`. The evaluator includes all six rows from expressions through extension below. Parsing, validation, emission and pipeline work stay fixed. This is a sensitivity calculation. It assumes no interactions and extrapolates sampled proportions to the ordinary executable.

## Exclusive phase shares

Each rooted stack sample belongs to its innermost marked phase. The table shows percentages of experiment 30 user cycles. The rows partition the samples, subject to rounding.

| Phase | Bootstrap 9 | Bootstrap 5 | Bulma 9 | Bulma 5 |
| --- | ---: | ---: | ---: | ---: |
| Parse and validate | 12.9 | 12.0 | 8.4 | 8.0 |
| Expressions | 29.8 | 31.1 | 20.5 | 20.8 |
| Builtins | 3.8 | 3.5 | 4.8 | 4.9 |
| Functions, mixins, arguments and bindings | 11.1 | 9.5 | 15.2 | 14.9 |
| Statements, modules and declarations | 13.1 | 12.1 | 18.2 | 19.0 |
| Style rules | 8.6 | 8.4 | 8.7 | 8.1 |
| Extension | 13.8 | 15.0 | 14.3 | 14.3 |
| CSS emission | 3.8 | 4.5 | 5.4 | 5.5 |
| Pipeline | 3.1 | 4.0 | 4.4 | 4.4 |

The nearest active `run_mixin` accounted for 47–48% of Bootstrap expression cycles and 72–73% of Bulma expression cycles. A user function inside a mixin gets its own samples. Direct function or mixin ancestors occurred in 51–53% and 48–49% of **all** cycles. Binding arguments and entering or leaving lexical frames alone took 1.7–1.8% and 0.3%. These are different views of the same samples.

Extension still led requested allocation traffic at 4.27 MB on Bootstrap and 9.73 MB on Bulma out of 18.30 MB and 41.00 MB respectively. These are cumulative allocation requests, not peak memory.

## Which bodies matter?

The [untimed observer](../../profile32/owner.rs) attributes each expression entry to the innermost active call. The argument column is a subset of visits. It includes expressions evaluated before the callee enters its lexical environment. Direct calls can return early through an existing specialization. For instance, only 59 of 1,766 `divide` calls entered the interpreter. Calls through first-class references have their own labels. Names are aggregated across definitions.

| Framework and body | Visits | Arguments | Interpreted entries | Body cycles, % | Body instructions, % |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bootstrap · generate-utility | 74,887 | 579 | 289 | 19.75 / 19.83 | 19.21 / 20.62 |
| Bootstrap · divide | 46,689 | 1,225 | 59 | 5.43 / 5.70 | 7.60 / 7.74 |
| Bootstrap · luminance | 18,138 | 298 | 298 | 6.26 / 6.29 | 7.12 / 6.95 |
| Bulma · generate-color-palette | 127,245 | 126 | 21 | 28.67 / 28.61 | 31.83 / 31.93 |
| Bulma · bulmaColorLuminance | 20,979 | 10,055 | 221 | 1.82 / 1.63 | 1.57 / 1.66 |

The last two columns come from [separate sampling builds](../../tools/profile32_focus.py). They measure the share of the **whole compile** under each marked interpreted body, including nested work up to the next marked body. They exclude the marked body's own argument evaluation, binding and fast paths. Each sample counts at most once. These shares overlap the phase table. The high visit count for `divide` would overstate its CPU cost if used alone to choose a target.

### Next experiment

Start with Bootstrap's utility loop. Its body visited 11,102 `if` calls and 8,555 `map-get` calls. The `@each` repeatedly derives property names, class names and state lists from the same utility configuration. Test whether a group of local assignments can reuse the first iteration's values when its inputs remain unchanged. Keep key-dependent expressions, mutation, diagnostics and the ordering of emitted declarations observable. [Experiment 22](../reuse/README.md) already found limited benefit in enlarging an individual map cache.

Bulma offers a second test of the idea. The palette body visited 9,702 `hsl` calls and 9,723 calls to `fn.bulmaColorLuminance` while pairing background and foreground shades. Measure repeated foreground inputs before deciding how much of the nested loop to reuse. Counts include call expressions even when a previous optimization handles their results.

## Measurement limits and checks

* On 2026-12-19, the ordinary Rust drivers used `-O -Cpanic=abort -Ccodegen-units=1` and the scoped allocator. Each process read the entry file once. Compiles repeated parsing, imports, evaluation and expanded emission. Four alternating rounds yielded eight warmed samples per engine on each CPU. The wall timer excludes warmup. Process-wide perf counts include it and are divided by the number of compiles including warmup.
* The two stack observers preserve frame pointers and mark evaluator boundaries. Of 48 captures over six inputs, two CPUs, two events and two compiler versions, at least 96.3% of samples per capture were rooted at compile. There were 463,218 rooted samples. The experiment 30 stack build changed user instructions by about +3.5–3.6% on the frameworks. Relative to that stack build, the five extra name markers changed instructions by +0.02%, but user cycles varied from −6.0% to +18.4%. Treat cycle shares as estimates.
* Six drivers matched stock CSS and stderr on 131 inputs in both styles. The [Dart Sass 1.104.1 comparison](../../tools/storage_bench.py) retains two known adjustments for the compressed Bootstrap banner and an empty custom property. All 12 experiment 26 counter records reproduced the [previous profile](../hotspots/README.md). The separate named observers matched CSS, stderr and visit totals for all six profiled inputs in both styles. The marked build matched the two frameworks in both styles. No production compiler source changed.

## Reproduce

Run `python3 tools/profile32_report.py` to validate the captures and regenerate the interactive page in memory. Rebuilding requires GNU Make 4.3+, patch, Python 3.12+, Rust 1.100.1, Node, npm, Linux perf user counters with call chains, and a sibling sasso checkout containing the pin or `SASSO_DIR`. Choose two available CPU IDs and run measurements serially. Use the same IDs for both profiling passes.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j4 profile32 test-profile32-owners build/profile32-marked
make test-profile32
make bench-profile32 BENCH_ARGS="--cpu 9 --rounds 4"
HOTSPOTS_CONFIRM=1 make bench-profile32 BENCH_ARGS="--cpu 5 --rounds 4"
make bench-profile32-focus BENCH_ARGS="--cpu 9 --rounds 4"
HOTSPOTS_CONFIRM=1 make bench-profile32-focus BENCH_ARGS="--cpu 5 --rounds 4"
python3 tools/profile32_report.py build --write
```

[Phase counters](profile32-traffic.json) · [Named visits](profile32-owners.json) · [Time 9](profile32-time-9.json) · [Time 5](profile32-time-5.json) · [Stacks 9](profile32-stacks-9.json) · [Stacks 5](profile32-stacks-5.json) · [Marked bodies 9](profile32-focus-9.json) · [Marked bodies 5](profile32-focus-5.json)
