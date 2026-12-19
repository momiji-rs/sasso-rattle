# Experiment 38 · Where the compiler spends time after the loop optimizations

**Bulma now spends more user cycles in `@extend` (16.4–16.7%) than in expression evaluation (11.6–12.0%).** Bootstrap still spends 28.8–29.6% on expressions. Across both frameworks the best shared experiment is to reduce temporary allocations when applying extensions and combining selectors. For Bootstrap alone, the largest marked Sass body is still `generate-utility`.

[Download the interactive profile](model.html) and open it locally. Pick an input, CPU and event. Change a phase's speed to see its effect on the 10× target. The lower tables compare Sass bodies and split extension work into six parts. All data is embedded.

## What changed since the last profile?

The previous profile used [experiment 30](../pathmemo/README.md). This run compares that evaluator with [experiment 37](../tailguard/README.md), including color reuse, paired conditionals, palette scans and early termination of map tests. The reference is [stock sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). All three were measured in the same run. Experiment 38 adds observers and leaves compiler behavior unchanged.

* **Bulma 1.0.4** used 19.96% fewer user instructions and 11.77–14.86% fewer user cycles than experiment 30. Expression visits dropped from 240,705 to 134,407. Of the 106,298 visits removed, 96,464 came from `generate-color-palette` and 9,834 from `bulmaColorLuminance`. The palette body's share of all cycles fell from 28.35–28.92% to 17.72–18.09%.
* **Bootstrap 5.3.8** recorded 188,344 expression visits in both builds. Instructions rose 0.16%. Cycle changes ranged from −1.85% to +1.46%. The Bulma optimizations do little for Bootstrap.

The ratios below divide a reference median by experiment 37's median. Pairs show logical CPUs 9 and 5. Timings cover expanded CSS. The wall ratios varied on this shared host, particularly on the outer-write control. User instructions were more repeatable.

| Input | Wall vs stock | User cycles vs stock | User instructions vs stock | User cycles vs experiment 30 |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap | 2.08 / 2.34 | 2.17 / 2.38 | 2.76 / 2.76 | 0.99 / 1.02 |
| Bulma | 5.32 / 4.48 | 4.27 / 4.58 | 5.72 / 5.72 | 1.17 / 1.13 |
| Font Awesome 6.7.2 | 1.01 / 1.04 | 1.05 / 1.04 | 1.03 / 1.03 | 1.00 / 0.99 |
| Large stylesheet | 1.13 / 1.07 | 1.10 / 1.06 | 1.08 / 1.08 | 1.02 / 1.07 |
| Heavy `@extend` | 1.21 / 0.98 | 1.08 / 0.98 | 1.10 / 1.10 | 1.01 / 1.01 |
| Outer writes | 11.48 / 9.17 | 10.69 / 9.25 | 14.92 / 14.92 | 1.00 / 0.97 |

## What it would take to reach 10×

The cycle model uses `r / (1 − p + p / s)`, where `r` is stock cycles divided by current cycles, `p` is a phase's share of current cycles and `s` is the proposed speedup. Phase proportions come from stack samples. These projections assume the rest of the compile stays fixed and do not predict wall time.

| Scenario in user cycles | Bootstrap | Bulma |
| --- | ---: | ---: |
| Further reduction needed for 10× stock | 76.2–78.4% | 54.2–57.3% |
| If expressions cost nothing | 3.04–3.38× | 4.83–5.20× |
| If all extension work cost nothing | 2.53–2.80× | 5.13–5.48× |
| If the full evaluator ran 10× faster | 7.46–8.36× | 13.95–15.55× |

For Bulma the evaluator would need roughly 3.2–3.9× its current speed to reach 10× stock. For Bootstrap the work outside the evaluator already consumes 20.5–21.2% of current cycles. The budget for **all** work at 10× stock is 21.6–23.8%. The small difference is sensitive to sampling error. Bootstrap needs improvements across parsing, evaluation and emission to leave useful headroom.

### Exclusive user cycles in experiment 37

The innermost marked phase owns the sample. Percentages sum to 100% within rounding. The evaluator spans expressions through extension.

| Phase | Bootstrap 9 | Bootstrap 5 | Bulma 9 | Bulma 5 |
| --- | ---: | ---: | ---: | ---: |
| Parse and validate | 11.1 | 11.8 | 9.1 | 9.3 |
| Expressions | 28.8 | 29.6 | 11.6 | 12.0 |
| Builtins | 4.1 | 3.8 | 5.8 | 5.4 |
| Functions, mixins, arguments and bindings | 9.9 | 10.1 | 14.7 | 15.5 |
| Statements, modules and declarations | 14.3 | 13.1 | 19.0 | 19.1 |
| Style rules | 7.3 | 8.0 | 9.3 | 10.0 |
| Extension | 14.4 | 14.9 | 16.7 | 16.4 |
| Emit CSS | 5.5 | 4.7 | 7.6 | 6.8 |
| Pipeline | 4.6 | 4.0 | 6.3 | 5.6 |

The [Sass body samples](../../tools/profile38_focus.py) use a separate build with 14 named markers. A body includes its descendants up to the next marked body. These shares overlap the phase table. Bootstrap's `generate-utility` accounts for 18.62–19.11% of all cycles, `luminance` for 5.83–6.04% and `divide` for 5.47–5.74%.

High visit counts can be misleading. In Bulma, all 23,494 visits attributed to `getVar` and all 14,053 attributed to `register-var` were for arguments. Neither entered its ordinary interpreted body. Investigate argument evaluation and construction before adding another body cache. [Named visits](profile38-owners.json)

## Inside extension

[Two additional observers](../../tools/profile38_extend.py) subdivide the extension phase at 11 nested function boundaries. Shared helpers such as `parse_list` count only when called inside this phase. The table reports shares of the **entire compile** in the detailed stack build. Small variations from the first phase table reflect a separate sample and the added function boundaries.

| Work | Bootstrap cycles | Bulma cycles | Bootstrap allocations | Bulma allocations |
| --- | ---: | ---: | ---: | ---: |
| Apply and combine selectors | 5.70–5.82% | 8.38–8.41% | 63,538 | 161,922 |
| Parse selector lists | 1.53–1.64% | 1.33–1.35% | 10,759 | 13,724 |
| Check media conflicts | 3.44–3.64% | 0 samples | 650 | 0 |
| Build extension plans | 0.60–0.61% | 2.09–2.14% | 3,740 | 20,649 |
| Check and cache rule lists | 2.17–2.22% | 2.43–2.49% | 1,119 | 956 |
| Traverse scopes and other work | 0.78–0.84% | 2.54–2.62% | 1,269 | 6,157 |

The [allocator counters](profile38-traffic.json) record requests reaching the scoped allocator. Peak memory and time spent allocating are separate quantities. Extension accounted for 81,075 of 254,555 requests on Bootstrap and 203,408 of 506,106 on Bulma. The detailed allocation counts, requested bytes, reallocations and copied bytes reconcile exactly with the original observer in both CSS styles.

**Next experiment.** Measure which intermediate selectors get cloned and discarded in `extend_selectors`, `extend_complex_breaks` and `extend_list_batch`. Test sharing unchanged complexes while preserving order, line breaks and extension budgets. These routines collectively account for 74.1–74.8% of the heavy extension control's cycles. Halving their cost would save about 2.9% of a Bootstrap compile and 4.2% of a Bulma compile. The synthetic case should expose regressions, while the frameworks determine practical value.

## Checks and measurement limits

Measured 2026-12-19 on a shared AMD Ryzen AI MAX+ 395 running x86-64 Linux with Rust 1.100.1. Timed builds use the scoped allocator and `-O -Cpanic=abort -Ccodegen-units=1`. Each compile parses, imports, evaluates and emits expanded CSS. The entry file is read once per process.

* The [timing and sampling harness](../../tools/hotspots.py) interleaves stock, the two ordinary builds and their stack builds for eight passes. CPU 5 reverses case and sampling order. The internal timer covers warmed compiles. User counters include process startup and the extra warmup compile. Some builds and correctness checks overlapped the first pass on this shared machine. Ratios are indicative.
* Linux perf recorded one sample per 180,001 user cycles or instructions. The 48 main captures contained 516,822 samples with a compile root, the 16 named captures 229,362 and the 12 extension captures 172,338. At least 95.9% of samples per capture had a compile root. Only those samples enter the tables.
* Frame pointers and explicit function boundaries raised user instructions by 3.46–3.62% on the two frameworks in experiment 37. The corresponding cycle differences ranged from −2.6% to +12.7%. Splitting extension work changed cycles by −1.95% to +1.29% relative to the stack build on these frameworks. Treat the small differences between sampled shares cautiously.
* The six ordinary, stack and allocation builds agreed with stock CSS and stderr for 157 inputs in both styles. The [Dart Sass 1.104.1 CSS check](../../tools/storage_bench.py) retains the two existing adjustments for the compressed Bootstrap banner and an empty custom property. The previous profile's 12 traffic records and six named visit records reproduced exactly. Marked builds matched both frameworks in both styles. Extension observers also matched the heavy extension case.

## Reproduce

Run `python3 tools/profile38_report.py` to validate the stored measurements and check the interactive file. Fresh captures require GNU Make 4.3+, patch, Python 3.12+, Rust 1.100.1, Node, npm, Linux perf with user counters and call chains, and a sibling sasso checkout containing the pin or `SASSO_DIR`. Use two available logical CPUs and keep the benchmark runs serial.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j6 test-profile38 build/profile38-before build/profile38-after build/profile38-extend-stack build/profile38-extend-meter
for target in bench-profile38 bench-profile38-focus bench-profile38-extend; do
  make "$target" BENCH_ARGS="--cpu 9 --rounds 4"
  HOTSPOTS_CONFIRM=1 make "$target" BENCH_ARGS="--cpu 5 --rounds 4"
done
python3 tools/profile38_report.py build --write
```

| Raw samples | CPU 9 | CPU 5 |
| --- | --- | --- |
| Full compiles | [time and counters](profile38-time-9.json) | [time and counters](profile38-time-5.json) |
| Phase samples | [stacks](profile38-stacks-9.json) | [stacks](profile38-stacks-5.json) |
| Sass bodies | [marked](profile38-focus-9.json) | [marked](profile38-focus-5.json) |
| Extension | [detail](profile38-extend-9.json) | [detail](profile38-extend-5.json) |
