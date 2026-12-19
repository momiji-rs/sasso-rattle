# Experiment 19 · How much work can a builtin call skip?

**Bulma executed 8.43% fewer user instructions and used about 6 MiB less peak memory** than [experiment 18](../partial/README.md). Faster numeric `hsl()` construction contributed the largest share. Bootstrap saved 1.41% of instructions, mainly from skipping searches for unshadowed global functions. Neither framework needed the separate string index tested below.

Both drivers use generated Rust copies of [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). The independent reference throughout is experiment 18's `recipe-run reuse`, including its earlier evaluator optimizations. This isolates changes to sasso's runtime architecture. It provides no new evidence about Rattle code generation.

## Isolating builtin costs

[The first driver](../../tools/intrinsic_source.py) adds five switches to the previous evaluator. Each row below compares complete in-process compilation with the **same executable** in `base` mode unless indicated. Speedup is reference median time divided by candidate median time, in CPU 9 / CPU 5 order. Values above 1 mean faster compilation.

| Bulma 1.0.4 | In-process speedup | User instructions |
| --- | ---: | ---: |
| `dispatch` · construct numeric HSL after argument evaluation | 1.14× / 1.11× | −3.06% |
| `bind` · also read three HSL variables directly | 1.05× / 1.14× | −4.57% |
| `bind` relative to `dispatch` | 1.01× / 1.04× | −1.56% |
| `names` · skip known absent lexical definitions | 1.13× / 1.00× | −0.36% |
| `ratio` · evaluate simple numeric arguments to `math.div` | 0.93× / 1.16× | −1.56% |
| `keys` · search the map directly in `list.index(map.keys(…))` | 0.99× / 1.12× | −2.33% |
| `all` · all shortcuts | 1.08× / 1.08× | −8.82% |

The [implementation](../../intrinsic/ops.rs) and [untimed counters](intrinsic-counts.json) explain why coverage differs.

- **Dispatch and arguments.** The driver extracts the numeric tail of the pinned HSL constructor. It accepts finite unitless or degree hues and two finite percentages. It preserves saturation handling, hue normalization and color metadata. The later path keeps argument evaluation and host resolution. The earlier path accepts three plain lexical variable reads after checking for user and star overrides, with no host functions registered. In combined mode 9,702 Bulma calls took the earlier path and 24 took the later one. On a [4,096-iteration control](../../tools/intrinsic_cases.py), direct binding saved another 18.60% of instructions relative to dispatch alone. Changing the first argument to `$h + 5` made that check cost 1.46% extra.
- **Name resolution.** Four bits record whether the evaluator has seen a definition of `hsl`, `map-get`, `map-has-key` or `type-of`. A definition, including a forwarded name, disables the corresponding shortcut for the remainder of the compile. Star and host checks stay in place. Bootstrap skipped 11,807, 4,138 and 3,547 lexical searches for the three non-color names. This switch alone saved 1.69% of instructions against the same executable. The definition bookkeeping remains in its disabled mode.
- **Arithmetic.** Earlier work already dispatched numeric division directly. This path also reads unitless variables, literals and single additions, with an optional pair of parentheses. Bulma used it 10,953 times. The interpreter handles expressions that could call user code or raise an error.
- **Key positions.** In 3,477 Bulma calls the consumer only needed a one-based position or null. A scan with Sass equality preserves the first match and avoids allocating and cloning the list of keys. Both module bindings are checked. Only variable operands qualify.

### Against the independent experiment 18 executable

| Input | All shortcuts, CPU 9 / 5 | User instructions |
| --- | ---: | ---: |
| Bootstrap 5.3.8 | 1.24× / 1.10× | −1.41% |
| Bulma 1.0.4 | 1.25× / 1.25× | −8.43% |
| Font Awesome 6.7.2 | 0.96× / 0.89× | +0.17% / +0.16% |
| Generated large stylesheet | 0.95× / 0.97× | +0.14% |
| HSL with three variables | 1.77× / 1.61× | −41.36% |
| HSL with a computed hue | 1.45× / 1.47× | −26.67% |
| Division with two sums | 1.42× / 1.43× | −22.49% |
| Position of the first of 10 keys | 2.86× / 1.92× | −52.55% |

The two independent executables include layout and code generation differences. The different timing ratios for Bulma above show why the same-binary controls matter. Measurements cover parsing, evaluation and emission for each compile. [CPU 9 samples](intrinsic.json) and [CPU 5 samples](intrinsic-confirm.json) label independent comparisons `vs_recipe`. The `bind_vs_dispatch` comparison uses dispatch as its reference. All remaining `stock_us` arrays are disabled-mode measurements.

## Changing keys

[Experiment 18](../partial/README.md) could reuse a single fixed result. The [second driver](../../tools/positions_source.py) starts with all shortcuts active and adds a [per-evaluator index](../../intrinsic/positions.rs) shared by fused position searches and selected two-argument map lookups.

For string keys in maps with at least 64 entries, the driver counts comparisons. Once the total reaches three times the map length, the next query builds a table of first positions by exact string text. In this compiler Sass string equality ignores quotes. Other key types retain the Sass equality scan. The cache follows one map at a time using a weak reference to its copy-on-write entry vector. Changing vectors clears the table. The 64-entry threshold and three-scan budget are experimental choices.

| Input | Index vs scan in second driver | Index vs experiment 18 | Instructions vs experiment 18 |
| --- | ---: | ---: | ---: |
| Position of first key | 1.08× / 0.93× | 26.43× / 27.45× | −92.87% |
| Position of last key | 7.77× / 8.70× | 31.09× / 34.57× | −95.16% |
| Position of a changing key | 5.83× / 4.77× | **27.98× / 27.91×** | −93.76% |
| `map.get` with a changing key | 6.55× / 7.28× | **7.39× / 7.30×** | −84.56% |
| `map.get` with the first key in a variable | 1.28× / 1.02× | 0.95× / 0.99× | +1.40% |
| Repeated mutation and mixed key types | 1.81× / 1.56× | 2.69× / 2.72× | −57.42% |

The first five rows use 1,024 entries. The position tests perform 1,024 queries, and the changing `map.get` test repeats experiment 18's 2,048 interpolated queries. All include map construction and emission of a small summary. [The mutation control](../../tools/positions_bench.py) removes and reinserts a key every 64 iterations. It also checks null values, missing strings and unit equivalence.

[Audit results](positions-counts.json) show why the combined speedup is larger than the gain from indexing alone.

- Searching for the first key never built a table. Avoiding the temporary key list accounted for the gain. The first driver alone measured 28.34× / 30.30× here.
- Searching for the last key triggered the index after three scans. For changing keys it took 77 scans, leaving 947 indexed position queries. The first driver alone measured 5.41× / 6.13× on changing keys.
- Changing the map caused 16 builds across 16 distinct versions. No index was built in Bootstrap or Bulma. Relative to the first driver, adding the second driver increased instructions by 0.24% and 0.14% respectively.

[CPU 9](positions.json) and [CPU 5](positions-confirm.json) include `index` against the second driver's `scan` mode, `vs_intrinsic` against the first driver's `all` mode and `vs_recipe` against experiment 18. The separate programs include changes to dispatch and layout, even when the table stays empty.

## Process measurements

The shared host was busy. To check the wall clock results, [a separate harness](../../tools/intrinsic_cpu.py) measured child CPU time (user plus system) for a fresh process performing two full compiles, including startup and output. The tables use medians from six launches in alternating order on each CPU. Ratios are computed before rounding.

| Input | First driver vs experiment 18, CPU time | Indexed driver vs experiment 18, CPU time | Indexed driver vs stock sasso, CPU time |
| --- | ---: | ---: | ---: |
| Bootstrap | 1.00× / 1.01× | 1.00× / 0.98× | 1.86× / 1.80× |
| Bulma | 1.08× / 1.10× | 1.09× / 1.07× | 2.94× / 2.71× |
| Position of a changing key | 6.23× / 6.94× | 18.02× / 21.69× | 23.69× / 28.00× |
| `map.get` with a changing key | 0.99× / 1.00× | 4.10× / 3.78× | 4.31× / 3.96× |

The stock comparison includes all prior optimizations. [CPU 9](intrinsic-cpu-9.json) and [CPU 5](intrinsic-cpu-5.json) also record elapsed time for each launch.

For **one compile per process**, elapsed time for the indexed driver against experiment 18 improved 12.07× / 14.25× on changing positions and 3.48× / 2.50× on changing map reads. Bulma's median peak RSS fell from 52.8–52.9 MiB to 46.8–46.9 MiB with the first driver. Bootstrap stayed near 24.5 MiB. Peak RSS uses three separate Linux VmHWM samples for outputs over 4 KiB. A small output cannot reliably block the pipe, so those arrays are empty.

- First driver, [CPU 9](intrinsic-process-9.json) and [CPU 5](intrinsic-process-5.json).
- Indexed driver, [CPU 9](positions-process-9.json) and [CPU 5](positions-process-5.json).

**Takeaway.** The framework evidence favors the numeric HSL and fused builtin paths. Bootstrap's lower instruction count yielded little change in process CPU time. Large ordered key searches can exceed 10× even with a different key each time. The index has no measured benefit on either framework. Direct map reads and position queries solve different problems and have different baselines.

## Correctness

- [All nine modes](../../tools/intrinsic_spec.py) matched experiment 18's CSS and success status on 13,841 pinned UTF-8 SCSS cases in each of expanded and compressed styles. Each style had 10,724 successes and 3,117 errors. This compares library results and stderr without fixture-specific CLI flags. It does not score the suite's expected output.
- [All 60 diagnostic differences](intrinsic-spec.json) concerned stack overflow positions in the same four deeply nested inputs seen in experiment 18. Frame size affects the byte-based guard. It remains enabled. [Dart Sass 1.104.1](intrinsic-overflow.json) reported three syntax errors and one stack-size error there.
- On 63 inputs, all modes matched stock CSS and stderr in both styles. The stock CSS check against Dart Sass 1.104.1 retains [two earlier adjustments](../../tools/storage_bench.py) for compressed Bootstrap banner indentation and an empty custom property in `output_guards`. The 11 new inputs needed no adjustments. [Guards](../../intrinsic/guards.scss) and [shadowing](../../intrinsic/shadow.scss) exercise changing types, effects, namespace aliases and user definitions introduced after calls.
- Both drivers passed 232 unit tests with one ignored. [Focused checks](../../intrinsic/checks.rs) include a registered `hsl` function, source maps, warning order and errors. A separate negative test exposed a pre-existing difference. On 2026-12-19 Dart Sass 1.104.1 rejected `$h: 2; .a{x:hsl($h,20%,30%,$hue:4);}` for passing hue twice. Stock sasso, experiment 18 and these drivers all accepted it. The test checks fallback consistency and leaves that compatibility issue open.

## Reproduce

Measured 2026-12-19 on an AMD Ryzen AI MAX+ 395 with x86-64 Linux. Use GNU Make 4.3+, GNU patch, Python 3.12+, Node, npm, Rust 1.100.1 and a sibling sasso checkout containing the linked revision, or set `SASSO_DIR`. Adjust the CPU IDs for your machine. In-process measurements run three calibrated ABBA rounds per comparison, six samples per side. Linux perf measures `instructions:u` separately by subtracting a shorter run. Keep benchmark jobs serial because the counter file is shared. Omit `RUNTIME_PERF=1` where unavailable.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j3 positions
make -j2 test-intrinsic-units test-positions-units
make test-positions
make -j3 test-intrinsic-spec
for target in bench-intrinsic process-intrinsic bench-positions process-positions cpu-intrinsic; do
  RUNTIME_PERF=1 make "$target" BENCH_ARGS="--cpu 9 --rounds 3"
  INTRINSIC_CONFIRM=1 RUNTIME_PERF=1 make "$target" BENCH_ARGS="--cpu 5 --rounds 3"
done
```
