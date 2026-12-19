# Experiment 18 · Which part of a repeated expression stays constant?

**Specializing the fixed arguments of builtins saved 6.51% of full-compile user instructions on Bootstrap and 3.36% on Bulma.** Caching whole expressions in loops increased those counts by 3.17% and 3.91%. Wall times on this shared machine varied enough that the second run measured virtually no in-process speedup on either framework.

The one result over 10× came from repeatedly looking up a fixed key in a 1,024-entry map. Changing the key on every iteration removed the gain. Neither framework hit the fixed-key cache even once.

Both Rust experiments start independently from [experiment 17](../storage/README.md) with constant collection sharing enabled (`freeze`, 40-byte `Value`). They modify generated copies of [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). These results measure evaluator design and do not compare Rattle with Rust.

## Full compilation

Each cell shows the median time for the independent `freeze` executable divided by candidate time, first on CPU 9 and then on CPU 5. Values above 1 mean faster compilation. Instruction deltas use the same reference. Both runs agreed to the precision shown.

| Input | Whole expression, adaptive | Instructions | Fixed arguments, reuse | Instructions |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap 5.3.8 | 1.10× / 0.94× | +3.17% | 1.11× / 1.00× | −6.51% |
| Bulma 1.0.4 | 1.05× / 0.95× | +3.91% | 1.02× / 1.00× | −3.36% |
| Font Awesome 6.7.2 | — | — | 0.86× / 1.02× | +0.35% |
| Generated large stylesheet | — | — | 1.04× / 0.99× | −2.59% |
| Invariant branch | 3.03× / 3.17× | −75.74% | — | — |
| Fixed key, 64 entries | — | — | 3.37× / 3.32× | −67.33% |
| Fixed key, 1,024 entries | 12.61× / 11.37× | −92.81% | 13.68× / 12.03× | −92.71% |
| Replace 64-entry map every 128 iterations | — | — | 2.22× / 2.09× | −59.16% |
| Rotate keys, 1,024 entries | 0.93× / 0.88× | +0.74% | 1.01× / 0.95× | +0.47% |

Dashes indicate comparisons omitted from the in-process matrix. Each compile starts from SCSS and builds a new AST. Timings include parsing, evaluation and CSS emission. Each pair ran three calibrated ABBA rounds, six samples per side. The second run reversed the order of the within-executable variants. Linux perf measured `instructions:u` separately with fixed overhead subtracted.

In the raw data, only `vs_freeze` measures the independent baseline above. For other rows, `stock_us` measures the same executable with the new optimization turned off. That isolates the effect of enabling it while retaining changes in AST layout and dispatch.

- [Whole expression, CPU 9](partial.json) and [CPU 5](partial-confirm.json)
- [Fixed arguments, CPU 9](recipe.json) and [CPU 5](recipe-confirm.json)

## Whole expressions inside loops

The [loop tracker](../../partial/loops.rs) covers interpreted `@for`, `@each` and `@while` loops, including functions they invoke. Earlier native shortcuts can bypass this path. The [driver](../../tools/partial_source.py) places a slot on function calls and paired operands. A namespaced call or a binary expression more complex than two number or variable leaves can trigger analysis.

The [evaluator](../../partial/plan.rs) runs the first evaluation normally, preserving errors and short circuiting. After success it inspects syntax up to depth 16, 64 nodes and four distinct lexical variables. Only selected operations and builtins qualify. A hit requires the same builtin bindings and exact variable representations, including numeric bits and units, string quoting or shared immutable storage. A mismatch executes the interpreter and leaves the original snapshot intact. Nothing is evaluated early in an unselected branch.

`literal` excludes variables. `binary` and `calls` each permit variables with one family of expressions. `all` enables both. `adaptive` stops checking a node after two cumulative dependency misses. Here the reference is the same executable in `base` mode.

| [Generated input](../../tools/partial_cases.py), 4,096 iterations | Literal only, CPU 9 / 5 | Adaptive, CPU 9 / 5 | Adaptive instructions |
| --- | ---: | ---: | ---: |
| Sum a formula with fixed scale | 1.39× / 1.60× | 1.99× / 1.91× | −69.07% |
| Use that formula in an `@if` condition | 1.37× / 1.31× | 3.47× / 3.29× | −77.09% |
| Replace scale with the loop counter | 1.50× / 1.64× | 1.58× / 1.69× | −33.19% |

Both fixed cases reused the outer result 4,095 times. The changing formula still contains the constant subtree `math.sqrt(81) * math.div(40, 5)`. On real inputs the [untimed counters](partial-counts.json) tell a different story. Bootstrap reused 3,199 results, including 3,005 comparisons. Bulma reused only 316 results, including 20 calls to `color.channel`. Even against the same executable's disabled mode, adaptive checks added 0.16% and 0.90% of instructions respectively.

## Fixed builtin arguments

The [second driver](../../tools/partial_recipe.py) skips loop tracking. At a supported call site it prepares the static arguments once and [reads the current variables](../../partial/recipe.rs) on every invocation. For example, the channel and color space can be fixed even if the color changes. The code checks module ownership and falls back for unsupported argument shapes and types. Global calls respect user and star bindings, bypass specialization when host functions are registered and preserve deprecation reporting. Both experiments skip plain CSS, supports declarations and source maps.

- `module` handles selected forms of `math.div`, `color.channel`, `meta.type-of`, `map.get` and `map.has-key`.
- `global` handles selected forms of `map-get`, `map-has-key` and `type-of`. `both` enables both groups.
- `reuse` additionally remembers the last result for a literal key and a map of at least 32 entries. It retains the map and checks the identity of the entry storage before returning the saved result.

[Counts across the whole compile](recipe-counts.json) include calls outside loops. Bootstrap specialized 11,807 global map reads, 4,138 key checks and 3,258 type queries. Global specialization alone saved 6.96% of instructions against the same binary's disabled mode. Bulma specialized 19,693 channel reads. Module specialization alone saved 4.02% there.

The fixed-key tests read the final entry 2,048 times. Reuse avoided 2,047 lookups. Replacing the map every 128 iterations forced exactly 16 lookups and allowed 2,032 hits. Interpolating a different key on each iteration produced zero hits. The best follow-up for frameworks is to isolate per-builtin dispatch and argument costs, especially global map operations on Bootstrap and channel extraction on Bulma.

## Fresh processes

Each cell compares median elapsed time across six new processes per engine, on CPU 9 / CPU 5. The stock column includes gains inherited from earlier experiments.

| Input | Fixed arguments with reuse vs freeze | Same candidate vs stock sasso |
| --- | ---: | ---: |
| Bootstrap | 1.10× / 1.10× | 1.96× / 1.78× |
| Bulma | 0.96× / 1.04× | 2.50× / 2.56× |
| Fixed key, 1,024 entries | 3.39× / 3.02× | 3.48× / 3.33× |
| Rotate keys | 1.07× / 0.96× | 1.04× / 1.00× |

The [process harness](../../tools/output_process.py) also collects Linux VmHWM in three separate processes when CSS exceeds the 4 KiB pipe capacity. Smaller outputs cannot reliably keep the process blocked for sampling, so those arrays are empty. Bootstrap median peak RSS went from 25.7–25.8 MiB to 24.4–24.5 MiB. Bulma stayed near 53 MiB.

Raw process data covers [whole expressions on CPU 9](partial-process-9.json) and [CPU 5](partial-process-5.json), plus [both approaches on CPU 9](recipe-process-9.json) and [CPU 5](recipe-process-5.json).

## Correctness and limits

- All six expression modes and five builtin modes matched the previous executable's CSS and stderr on 52 inputs in expanded and compressed styles. The [oracle check](../../tools/storage_bench.py) also compared stock CSS to Dart Sass 1.104.1. It retains two earlier adjustments for compressed Bootstrap banner indentation and a missing empty custom property in `output_guards`. All nine new inputs passed without adjustments. [Loop guards](../../partial/guards.scss) and [shadowing tests](../../partial/shadow.scss) include changing values, short circuiting, user functions, custom namespaces and null map values.
- The [suite comparison](../../tools/partial_spec.py) covered 13,841 pinned UTF-8 SCSS inputs in both styles. Each style had 10,724 successes with identical CSS and 3,117 errors across all modes. This compares library results with experiment 17. It does not apply fixture-specific CLI flags or score expected Sass output.
- [All 88 differences](partial-spec.json) were stack overflow diagnostics on four deeply nested inputs across 11 modes and two styles. The byte-based stack guard remains enabled. Frame size can change the reported error position even in disabled modes. [Dart Sass 1.104.1](partial-overflow.json) reported three syntax errors and one stack-size error on those inputs. The reference already differed from Dart Sass.
- Each test executable passed 230 tests with one ignored. [Additional checks](../../partial/checks.rs) compare formatted warnings, six host override calls, a source map and an error triggered only on the final iteration with the corresponding disabled mode. This is limited coverage of callbacks and maps.

## Reproduce

Measured 2026-12-19 on a shared AMD Ryzen AI MAX+ 395 running x86-64 Linux. Use GNU Make 4.3+, GNU patch, Python 3.12+, Node, npm, Rust 1.100.1 and a sibling sasso checkout containing the revision linked above, or set `SASSO_DIR`. The spec target fetches its pinned suite under `build/`. Adjust CPU IDs to fit the host. Run benchmarks serially because perf uses one counter file. Omit `RUNTIME_PERF=1` if counters are unavailable.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j3 partial build/partial-profile build/recipe-run
make -j2 test-partial-units test-recipe-units
make test-recipe
make -j2 test-partial-spec
for target in bench-partial process-partial bench-recipe process-recipe; do
  RUNTIME_PERF=1 make "$target" BENCH_ARGS="--cpu 9 --rounds 3"
  PARTIAL_CONFIRM=1 RUNTIME_PERF=1 make "$target" BENCH_ARGS="--cpu 5 --rounds 3"
done
```
