# Experiment 29 · Precompiling Sass functions and mixins

**Bulma needed 3.01% fewer user instructions** when two common callable bodies ran as short plans. The wall-time ratio ranged from 0.995× to 1.085×. Bootstrap never used either plan and ran about 3% slower in both passes. Keep this as a research variant. These measurements give no evidence of a tenfold whole-compiler speedup.

## What was compiled

[Experiment 27](../hotspots/README.md) attributed half of sampled cycles to calls **including their descendants**. Replacing argument binding alone could reach very little of that time. [Experiment 6](../vm/README.md) also measured a loss from interpreting individual expressions as bytecode. Here the unit of work is a complete callable body, including child calls whose behavior can be verified.

The [generator](../../tools/plans_source.py) adds a lazy slot to each lexical closure in [experiment 28's after_cache compiler](../lists/README.md). The [Rust implementation](../../plans/plan.rs) records either an unsupported shape or a sequence of parameter indices, literals and helper names. It resolves helpers against live lexical frames each time. No Sass names are hard-coded and no output is cached. Every compile pays to build its own plans.

* A function returns a quoted template. It can initialize a local from a helper and replace the local with a truthy argument. Interpolations can read slots or call existing pure template helpers. The initializer is checked even when its result will be overwritten.
* A mixin iterates a map and forwards key, value and other positional operands to a single declaration mixin. The plan bypasses the scope and argument setup for each entry. The existing declaration helper can only append in the selected output mode. If any row fails, the plan truncates the appended declarations, restores the prior visibility flag and lets the original evaluator retry the whole call.

Both paths run after argument evaluation and the previous template or declaration shortcut. They require at most eight parameters, no rest parameter, supported literal defaults and no keyword arguments after expansion. Source maps, host functions, starred imports in the owner and unsupported expressions retain the previous path. A plan never runs arbitrary Sass to find out whether a helper is safe.

## Full compile results

The comparison uses the two plans together against the previous executable. Wall ratios are previous median divided by candidate median. User instructions and wall ratios are shown in CPU 9 / CPU 5 order. The last two inputs intentionally repeat the eligible bodies.

| Input | Successful plan calls | User instructions | Wall ratio |
| --- | ---: | ---: | ---: |
| Bootstrap 5.3.8 | 0 | +0.039% / +0.039% | 0.970× / 0.974× |
| Bulma 1.0.4 | 1,605 | −3.008% / −3.007% | 1.085× / 0.995× |
| Font Awesome 6.7.2 | 0 | +0.006% / +0.005% | 1.039× / 1.038× |
| Large | 0 | +0.011% / +0.011% | 0.986× / 1.145× |
| [Template composition](../../plans/compose.scss) | 2,048 | −42.133% / −42.133% | 1.833× / 2.615× |
| [Map forwarding](../../plans/each.scss) | 256 | −33.378% / −33.378% | 1.292× / 1.652× |

A separate build with counters recorded 1,159 of 1,159 remaining calls to Bulma's `buildHslaString` and 446 of 447 calls to `register-vars` taking a plan. The latter covered 2,186 map entries. Counters run after prior specializations. The two plans left Bootstrap's call counts unchanged. Its busiest remaining function, `str-replace`, entered 319 times and uses recursion.

### Separating the two effects

These comparisons hold executable layout fixed by switching modes inside the candidate. The first row instead compares the candidate with both plans disabled against the previous executable, including changes in layout and dispatch. Figures are user instruction changes on CPU 9.

| Comparison | Bootstrap | Bulma |
| --- | ---: | ---: |
| Disabled vs previous | +0.013% | +0.099% |
| Function vs disabled | +0.011% | −1.845% |
| Mixin vs disabled | +0.015% | −1.258% |
| Both vs disabled | +0.025% | −3.104% |

The effects on Bulma were nearly additive. Timings were much noisier. Even on Bootstrap, enabling both plans inside the same executable yielded 0.829× and 1.146× with no successful matches. Instruction savings are the repeatable result.

## Next candidate

The remaining 1,674 calls to Bulma's `bulmaStringToNumber` all took quoted decimal strings. There were **21 distinct spellings**, including `"00"` (225 calls) and `"05"` (210). A number-only shortcut at entry would miss every call. An ideal per-compile cache could avoid at most 1,653 repeated conversions if they share one stable closure. This is an upper bound from the [argument histogram](plans-counts.json). A follow-up should check closure identity, module bindings and effects on the executed path before attempting reuse. This experiment did no such caching.

## Correctness and boundaries

* All four modes matched experiment 28 and stock sasso on 124 inputs in expanded and compressed styles, including emitted diagnostics. The [Dart Sass 1.104.1 comparison](../../tools/storage_bench.py) retains two prior adjustments for Bootstrap's compressed banner and an empty custom property in `output_guards`.
* [Guard inputs](../../plans/guards.scss) exercise truthy zero, a named argument, a list, a slash value after one successful row and redefinition of both helpers with side effects. [Rust tests](../../plans/checks.rs) compare four warnings in order and the source map JSON in both styles. A [late interpolation error](../../plans/late-error.scss) matched the prior diagnostic in all modes. Its message matches Dart Sass, which reports line 4, column 12 of the assembled input. Both Rust versions report 0, 0.
* [Both spec drivers](../../tools/plans_spec.py) compared 13,841 SCSS inputs per style with experiment 28, including 10,724 successful compiles and 3,117 errors. [Timed flags](plans-timed-spec.json) produced zero differences. With [ordinary optimization](plans-spec.json), the Stack Overflow column moved from 685 to 676 on issue 221260 and from 712 to 703 on 221264, in both styles and all four modes including disabled. Those 16 observations involve two inputs. The compiler checks stack bytes. [Dart Sass](plans-overflow.json) already differs on these inputs. This differential measures regressions relative to the previous build.

## Reproduce

Measured 2026-12-19 on a shared AMD Ryzen AI MAX+ 395, x86-64 Linux with Rust 1.100.1. The timed drivers use the scoped allocator and `-O -Cpanic=abort -Ccodegen-units=1`. Each process reads the entry file once, warms up and repeats parsing, imports, evaluation and expanded emission. Five calibrated ABBA rounds yield ten samples per side. CPU 5 reverses comparison order. The harness measures Linux perf `instructions:u` in separate batches and subtracts the shorter batch to remove startup and warmup.

Run `python3 tools/plans_report.py` to check published results. Rebuilding uses GNU Make 4.3+, patch, Python 3.12+, Node, npm and a sibling sasso checkout containing the pinned revision or `SASSO_DIR`. Choose available CPUs and run the benchmarks serially.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j4 test-plans-units test-plans test-plans-spec test-plans-timed-spec
RUNTIME_PERF=1 make bench-plans BENCH_ARGS="--cpu 9 --rounds 5"
PLANS_CONFIRM=1 RUNTIME_PERF=1 make bench-plans BENCH_ARGS="--cpu 5 --rounds 5"
python3 tools/plans_report.py build
```

[CPU 9](plans.json) · [CPU 5](plans-confirm.json) · [Call counts and error checks](plans-counts.json) · [Benchmark harness](../../tools/plans_bench.py)
