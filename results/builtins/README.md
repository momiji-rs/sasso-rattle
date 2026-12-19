# Experiment 07 · Repeated color calculations in Bulma

Bulma 1.0.4 compares foreground and background shades inside nested loops. The same foreground returns for many backgrounds. Stock sasso called `bulmaColorLuminance` 10,055 times in a single compile. **Only 221 calls needed to run the body** with a bounded cache for eligible functions. The test used the unmodified npm entrypoint. The patch has no Bulma names, source strings or precomputed colors.

## Full compilation results

Each cell gives the speedup over stock in [run A](builtin.json) and [run B](builtin-confirm.json). Each variant has its own stock control. Values above 1× indicate faster compilation.

| Input | Direct | Memo | Both | Hybrid |
|---|---:|---:|---:|---:|
| Bulma 1.0.4 | 1.20× / 1.23× | 1.74× / 1.75× | 1.82× / 2.79× | 2.08× / 1.65× |
| Bootstrap 5.3.8 | 0.96× / 0.94× | 0.97× / 0.81× | 1.12× / 1.01× | 1.62× / 1.39× |
| Font Awesome 6.7.2 | 1.00× / 0.95× | 0.93× / 1.00× | 0.95× / 0.97× | 0.96× / 1.06× |
| 16 repeated colors | 1.27× / 1.22× | 2.18× / 2.21× | 2.34× / 2.34× | 2.57× / 2.11× |
| 1,024 distinct colors | 1.37× / 1.33× | 1.08× / 0.94× | 1.24× / 1.36× | 1.13× / 1.36× |

**The most repeatable result is the reduction in retired instructions.** On Bulma, direct dispatch saved 12.2%, caching alone saved 49.0%, and combining them saved 52.3%. The hybrid build also cut Bootstrap instructions by 34.6%. Font Awesome has no clear time improvement.

| Input | Hybrid instruction change A / B | Stock peak RSS | Hybrid peak RSS | RSS change |
|---|---:|---:|---:|---:|
| Bootstrap 5.3.8 | −34.65% / −34.64% | 41.5 MiB | 44.2 MiB | +6.3% |
| Bulma 1.0.4 | −52.34% / −52.35% | 108.1 MiB | 75.5 MiB | −30.1% |
| Font Awesome 6.7.2 | −1.90% / −1.90% | 11.8 MiB | 11.9 MiB | +1.3% |

The host was busy. Bulma stock medians across the second run's pairs ranged from 147 to 243 ms. The 2.79× timing for both changes on CPU 5 needs a quieter replication. The two builds that included memoization and direct dispatch saved nearly identical instruction counts on Bulma. On Bootstrap, the hybrid build used more memory than stock. The build without the loop VM stayed within 0.2% of stock peak RSS on that input.

The unique-color control shows the cost of installing and probing a cache that never hits. Memoization alone added about 1.2% instructions on both runs. Direct dispatch alone saved 21.1% on that input. Applications with high color cardinality should test against their own entrypoints.

## Where the work went

An untimed census recorded 225,394 calls to namespaced built-in module members on Bulma. The direct implementation handled 207,116 of them. With memoization enabled, 49,772 calls still took these direct paths. The remaining difference is work eliminated before dispatch.

| Member | Direct calls without caching | Direct calls with caching |
|---|---:|---:|
| `math.div` | 71,159 | 12,155 |
| `color.channel` | 49,360 | 19,858 |
| `map.get` | 33,711 | 4,209 |
| `map.merge` | 30,165 | 663 |
| `meta.type-of` | 13,460 | 3,626 |
| `map.has-key` | 9,261 | 9,261 |

[Full counters](builtin-counts.json) are per expanded compilation. The stock build counts calls at entry to the module dispatcher and user-function calls after argument evaluation. The latter have a `user.` prefix. The other builds count successful specializations and color calls at three stages. `candidate` means one positional color for a single formal parameter. `eligible` means the static and live dependency checks passed. `hit` means the cache returned a number. Arity in the stock probe counts argument expressions, while direct hits count resolved arguments. The Bulma rows above have matching arities.

## Four Rust builds

1. [Direct dispatch](../../builtins/direct.rs) runs after namespace resolution, argument evaluation and the first deprecation hook. Six exact module signatures use the existing number, map and color primitives. Unsupported values and argument layouts continue through the original dispatcher using the already evaluated arguments.
2. [Memoization](../../builtins/memo.rs) attaches a cache to each eligible lexical function in one compilation. It accepts one positional color and stores only successful numeric results. The exact key includes the bit patterns of all RGBA channels, the stored spelling, and any modern space, missing channels and alpha. Each cache keeps the first 256 distinct keys. A full cache still serves existing entries.
3. **Both** combines those changes. Avoiding an entire function body overlaps with the work saved by cheaper built-in dispatch.
4. **Hybrid** adds [experiment 06's register VM](../vm/README.md) to both, targeting the numeric loops in Bootstrap. Bootstrap and Font Awesome did not hit the new direct or memoized paths.

The [source builder](../../tools/builtin_source.py) patches disposable copies of [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). Rust and ScopedAlloc stay fixed across builds.

### What can be cached?

The checker walks a restricted subset of function bodies. It tracks locals through declarations, branches, `@each` and `@for`, and accepts selected deterministic module operations and a single level of checked helpers. Every hit rechecks helper identity in the live lexical function chain. A replacement invalidates the old path. Arguments still run in the caller on every invocation. Functions with captured variable reads, explicit global writes, default arguments, unsupported expressions, direct warning statements or unknown calls fail the check. Source maps and plain CSS bypass reuse. The checker is conservative and specific to this snapshot. It has no formal purity proof.

### Controls and correctness

* [Palette control](../../builtins/palette.scss) runs the same 1,024 calls with either 16 colors or 1,024 distinct colors. The only edit in the generated input changes the modulus. The first case has 1,008 hits and the second has none.
* [Guard fixture](../../builtins/guards.scss) covers global reads and writes, helper replacement, defaults, alias resolution, color alpha, HSL hue, null map values and argument shapes outside the fast paths.
* [Capacity and effects](../../tools/builtin_matrix.py) visits 257 colors twice and verifies exactly 256 hits. It also checks repeated warnings, caller-side mutations, nonnumeric returns and spellings canonicalized by the pinned parser.
* The [main harness](../../tools/builtin_bench.py) checked 19 inputs in two styles. Each of four builds matched stock CSS and stderr in all 38 runs. Dart Sass 1.104.1 matched 37 of 38 stock CSS outputs. Compressed Bootstrap has the [known extra eight spaces](../runtime/framework-css.json) in its banner. Both pinned digests are required. Each build passed 227 upstream Rust unit tests with one ignored. Full sass-spec, source maps and error-path compatibility remain unverified.

## Reproduce

Use the pinned Rust toolchain, GNU Make 4.3+, Python 3.12+, Node, npm and a sibling sasso checkout containing the pinned commit. Set `SASSO_DIR` to use another checkout. The timings and memory checks below use Linux. Choose available CPU IDs and omit `RUNTIME_PERF=1` when perf counters are unavailable.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bootstrap@5.3.8 bulma@1.0.4 @fortawesome/fontawesome-free@6.7.2
make -j8 test-builtins test-builtins-units
python3 tools/builtin_matrix.py
RUNTIME_PERF=1 make bench-builtins BENCH_ARGS="--cpu 9 --rounds 3"
CALL_CONFIRM=1 RUNTIME_PERF=1 make bench-builtins BENCH_ARGS="--cpu 5 --rounds 3"
python3 tools/builtin_memory.py
```

Measurements on 2026-12-19 used Rust 1.100.1 on a Ryzen AI MAX+ 395. The [driver](../../runtime/framework.rs) reads the entry file once per process, warms up, then times full expanded compilations with a fresh importer and allocator scope. Parsing, imports, evaluation, diagnostics and CSS generation are included. Each invocation starts without cached Sass results. The [timing harness](../../tools/runtime.py) uses ABBA order with separate calibration for each binary and six process samples per side. The second run reverses the variant order on a different logical CPU. It covers the frameworks and palette controls. Additional controls appear in run A. Hardware counters estimate instructions per compile from the difference between N+1 and one timed iteration. Separate instrumented builds collect call frequencies.

The [memory harness](../../tools/builtin_memory.py) records Linux `VmHWM` for a fresh process after one compilation. A small stdout pipe holds the driver at its output write while the parent takes the reading, then the parent drains and checks the CSS. Values in the table are medians of [five runs per binary](builtin-rss-kib.json), including executable and allocator overhead. Reports are written to `build/`.
