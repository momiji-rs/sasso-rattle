# Experiment 21 · Can runtime work alone deliver 10×?

On full expanded compiles, [experiment 20](../bindings/README.md) achieved **2.25–2.34× on Bootstrap** and **2.93–3.19× on Bulma** by user cycles relative to [stock sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). Font Awesome was close to even. Only a synthetic loop updating a variable 64 scopes away approached 10×. This audit measures the cumulative Rust changes through experiment 20. It adds no compiler optimization or new Rattle backend.

**The strongest shared lead is repeated expression evaluation.** It still accounts for 32% of Bootstrap and 27% of Bulma. Even making all of that work free would only speed up today's builds another 1.47–1.48× and 1.36–1.38×. A path to 10× needs several phases to improve together.

Download [model.html](model.html) and open it locally to change the assumed speedup for each phase. The page contains all six workloads, both measurement runs and no external resources.

## Measured full compiles

Each pair gives CPU 9 then CPU 5 on the same shared host. A ratio above one favors experiment 20. The first three columns use matching optimization flags. The last one substitutes the older ThinLTO stock build to show how the choice of reference affects the result.

| Expanded input | User cycles | Elapsed time | User instructions | Cycles vs ThinLTO stock |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap 5.3.8 | 2.25 / 2.34 | 1.89 / 1.93 | 2.58 / 2.58 | 2.06 / 2.15 |
| Bulma 1.0.4 | 2.93 / 3.19 | 3.04 / 3.31 | 3.61 / 3.61 | 2.87 / 3.08 |
| Font Awesome 6.7.2 | 1.04 / 0.99 | 1.05 / 0.82 | 1.03 / 1.03 | 1.03 / 1.01 |
| Generated large stylesheet | 1.15 / 1.11 | 1.09 / 1.03 | 1.08 / 1.08 | 1.08 / 1.10 |
| Heavy `@extend` | 1.03 / 1.07 | 1.02 / 1.42 | 1.10 / 1.10 | 0.93 / 0.97 |
| Outer writes | 10.18 / 9.97 | 10.02 / 12.53 | 15.40 / 15.40 | 9.64 / 9.43 |

The elapsed time for Font Awesome regressed in the second run. Heavy extension also loses to the older stock build on cycles in both runs. Neither input supports a reliable speedup claim. The pairs show run-to-run variation, with only two CPU placements and no confidence intervals.

## Where the current cycles go

Shares below are percentages of CPU 9 user-cycle samples inside `compile`. Each sample goes to the nearest marked function on the stack. Columns sum to about 100% after rounding.

| Phase | Bootstrap | Bulma | Font Awesome | Large | Heavy extend | Outer writes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Parse and validate | 11.3 | 6.3 | 24.8 | 1.3 | 2.8 | 3.8 |
| Expressions | 32.0 | 26.6 | 19.2 | 16.7 | 0.8 | 70.9 |
| Builtins | 4.3 | 6.1 | 3.0 | 3.1 | 0.4 | 0.0 |
| Functions and mixins | 8.9 | 15.3 | 3.7 | 2.3 | 0.0 | 0.1 |
| Statements, declarations and modules | 12.1 | 17.6 | 20.4 | 27.5 | 1.9 | 24.5 |
| Style rules | 7.6 | 6.6 | 17.8 | 20.8 | 1.8 | 0.1 |
| Apply extensions | 14.3 | 11.5 | 2.9 | 4.6 | 88.0 | 0.1 |
| Emit CSS | 5.2 | 5.6 | 5.1 | 17.0 | 2.9 | 0.0 |
| Pipeline | 4.4 | 4.4 | 3.1 | 6.7 | 1.3 | 0.4 |

- **Calls.** 51.7% of Bootstrap and 55.8% of Bulma samples have `call_function` or `run_mixin` anywhere in the stack. This union includes the expressions, rules and statements those calls execute. The much smaller exclusive row covers argument handling, binding, frame changes, dispatch and function body control flow. The binding and frame boundaries alone account for 1.7% and 1.2%. Making the whole exclusive row free yields at most another 1.10× and 1.18×.
- **Selectors.** Style rules include selector preparation and rule bookkeeping. Applying extensions includes rewriting the output tree. Together they account for 21.9% of Bootstrap and 18.1% of Bulma. The 88% extension share on the stress case would greatly overstate the opportunity on frameworks.
- **Attribution.** Fast builtin paths inside expression evaluation stay there until they cross a marked builtin boundary. Imports can run under statement execution. Pipeline covers setup and cleanup around marked phases. Optimized tail calls and missing frames can shift work to the caller. The [classifier](../../tools/audit_stacks.py) also recognizes the recursive validator reached by tail call. See [all boundaries](../../tools/audit_source.py).
- **Absolute cost.** The share for Bulma extensions rose from 6.0% to 11.5% on CPU 9. Multiplying shares by median cycles gives roughly 36 million stock cycles and 24 million current cycles. The larger share reflects bigger gains elsewhere.

## Allocation requests and calls

One expanded compile per fresh counter process, stock → experiment 20. MB uses decimal units.

| Input | Allocation calls | Requested MB | Function expressions | User function entries | Callable frame entries |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bootstrap | 547,687 → 262,030 | 35.63 → 18.67 | 53,759 → 46,170 | 3,652 → 3,652 | 4,704 → 2,997 |
| Bulma | 1,620,519 → 595,580 | 104.02 → 41.99 | 318,955 → 104,603 | 67,020 → 25,343 | 73,622 → 4,100 |
| Font Awesome | 61,054 → 61,193 | 7.24 → 6.87 | 2,541 → 2,541 | 116 → 116 | 126 → 126 |

`Expr::Func` counts both bare and module-qualified expressions. Some never reach `call_function`. Specialized calls can skip `enter_callable`, which also handles mixins. The number of `run_mixin` entries stays at 996 on Bootstrap and 6,602 on Bulma. Entries to `eval_expr_inner` fell from 1,056,609 to 245,530 and from 2,166,727 to 407,229 respectively.

The [allocator meter](../../audit/traffic.rs) counts `ScopedAlloc::alloc` layout sizes, including replacement allocations during fallback reallocations. It records reallocations and fallback copy bytes separately. In-place growth adds no allocation call. The totals measure cumulative requests, excluding allocator internals, and say nothing directly about peak RSS or the fraction of CPU cycles spent allocating. Bootstrap extension requests fell from 16.78 to 4.56 MB. Bulma builtin requests fell from 36.31 to 3.24 MB.

## Modeled limits

The target is **10× the stock throughput**. Let `s` be stock cycles divided by current cycles. For each current phase with exclusive share `p` and assumed acceleration `r`, its new cost is `p / r`. The projected speedup over stock is `s / sum(p / r)`. Reaching 10× stock requires removing at least `1 − s / 10` of today's cost. An additional 10× over experiment 20 would require removing 90%.

Here “evaluator” includes **all six rows from expressions through extensions**, including declarations, module handling and selectors. Parsing, validation, emission and pipeline work stay fixed. Only the first column is a required cost reduction. The remaining columns show hypothetical full-compile ratios over stock.

| Input | Cut needed | 2× evaluator | 10× evaluator | Free evaluator |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap | 77.5 / 76.6% | 3.72 / 3.88 | 7.83 / 8.17 | 10.81 / 11.30 |
| Bulma | 70.8 / 68.1% | 5.03 / 5.50 | 11.87 / 13.09 | 17.99 / 19.97 |
| Font Awesome | 89.6 / 90.1% | 1.57 / 1.49 | 2.62 / 2.51 | 3.15 / 3.02 |
| Large | 88.5 / 88.9% | 1.83 / 1.75 | 3.53 / 3.25 | 4.58 / 4.12 |
| Heavy extend | 89.7 / 89.3% | 1.93 / 1.99 | 6.32 / 6.48 | 14.68 / 14.85 |

Holding other phases fixed, the evaluator would need roughly 29–47× on Bootstrap and 5.3–6.5× on Bulma to reach the target. Bootstrap's estimate is particularly sensitive to sampling error because its fixed share is close to the target budget. Font Awesome and Large cannot reach it under those assumptions. The model assumes independent phases with zero new overhead. It applies instrumented compile shares to ordinary process cycles, so startup, cache behavior and shifts between phases limit precision.

**Next experiment.** Count repeated visits to each expression site and distinguish stable inputs from changing values. Sampled leaves point to `read_site`, `Value::without_slash` and hash table work. Measure the safe reuse opportunity before adding a cache. Font Awesome warrants a separate parser experiment, especially identifier scanning.

## Method and checks

Measured 2026-12-19 on a shared AMD Ryzen AI MAX+ 395, Linux x86-64, Rust 1.100.1. Both ordinary binaries use `-O -Ccodegen-units=1 -Cpanic=abort`, a scoped allocator and a fresh filesystem importer per compile. Stock uses the original compiler and the framework driver. Current uses `directory-run expand`. Each invocation reads the entry file once and compiles the full stylesheet from source each time, including imports.

1. [Timing](../../tools/audit_time.py) alternates program order for six launches per variant per CPU. CPU 5 also reverses workload order. Ratios use separate medians on each CPU. Elapsed time covers the warmed in-process loop. Linux `perf stat` counts the entire process in user space, including the first untimed compile, driver overhead and CSS output, divided by the number of compiles. Iteration counts are calibrated independently for stock and current.
2. [Stack sampling](../../tools/audit_stacks.py) uses separate builds with frame pointers and marked functions kept out of line. This increased median instruction counts by 0.5–5.5% in paired comparisons. Sampling every 180,001 user cycles yielded 8,883–67,044 stacks containing `compile` per recording, at least 96% of all samples. Each inclusive method count uses a set to deduplicate recursion. Inclusive rows overlap. Only exclusive rows feed the model.
3. [Counting](../../tools/audit_inputs.py) uses a separate pair of binaries with scoped counters that restore the previous phase on return. No counter binary supplies timing data. Across 74 inputs in both CSS styles the six builds matched the earlier stock driver on CSS and diagnostics after removing meter output. Stock CSS was checked against Dart Sass 1.104.1 with [two inherited adjustments](../../tools/storage_bench.py) for compressed Bootstrap banner indentation and the missing empty custom property in `output_guards`. This check covers the audit corpus. Experiment 20's [broader results and limitations](../bindings/README.md) still apply.

Raw captures include [CPU 9 timings](audit-time-9.json), [CPU 5 timings](audit-time-5.json), [CPU 9 samples](audit-stacks-9.json), [CPU 5 samples](audit-stacks-5.json) and [allocation and call counts for both styles](audit-traffic.json).

## Reproduce

Run the published model with Python 3.12+ from the repository root. The check compares the embedded data with both sets of measurements. The expression and call ceilings are relative to experiment 20. The evaluator scenarios are relative to stock. The last column gives the required evaluator speedup, with a dash for an unreachable target.

```sh
python3 tools/audit_model.py --source results/audit --check
```

Fresh captures also require GNU Make 4.3+, patch, Rust 1.100.1, Node, npm, a sibling sasso checkout containing the pinned commit (or `SASSO_DIR`) and Linux perf with user hardware counters and call chains available. Choose two allowed CPU IDs. Run measurements serially. The last command writes a standalone page to `build/model.html`.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j5 test-audit
python3 tools/audit_time.py --cpu 9 --rounds 3
AUDIT_CONFIRM=1 python3 tools/audit_time.py --cpu 5 --rounds 3
python3 tools/audit_stacks.py --cpu 9
AUDIT_CONFIRM=1 python3 tools/audit_stacks.py --cpu 5
python3 tools/audit_model.py
```
