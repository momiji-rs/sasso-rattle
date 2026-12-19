# Experiment 08 · Edit latency and scalar memoization

**Small application edits crossed 10× on all three frameworks.** Each test changes actual CSS while keeping one imported framework independent of the application. Cold builds still evaluate that framework. Changing a resolved dependency or using its members forces a full evaluation.

## Two different questions

* **Within one compilation**, does expanding [experiment 07](../builtins/README.md) beyond color arguments pay for itself? The [scalar cache](../../incremental/scalars.rs) accepts one to three positional arguments, including numbers with at most one simple unit, strings, colors, booleans and null. Keys distinguish signed zero, units, quoting and color representation. The [checker](../../builtins/memo.rs) keeps the same restrictions on globals, effects and helpers. Results can be scalar values. Only the first 256 distinct keys per eligible closure are retained.
* **Between compilations**, what can survive an edit? The [session](../../incremental/edit.rs) keeps the compiled output of one isolated module, including the separator before the application rules. Each update recompiles the entire application section. It also resolves every recorded import again, reloads every recorded file and compares its complete contents, syntax and source map URL. The session returns a complete new CSS string. No evaluator objects, arena references or Sass function results cross compilation boundaries.

### Full compilation versus an edit

The [application](../../incremental/app.scss) follows a single explicit `@use` of Bootstrap 5.3.8, Bulma 1.0.4 or Font Awesome 6.7.2. The harness alternates a spacing variable between 4px and 7px and changes the text color. A local function reads the spacing variable and two rules use the result. Both input versions produce different CSS. Each row compares the **same scalar-enabled compiler** doing a fresh compilation and handling a changed entry after filling its session.

| Framework | Full → edit in run A | Full → edit in run B | Speedup A / B | Fewer instructions |
|---|---:|---:|---:|---:|
| Bootstrap | 34.81 → 0.42 ms | 39.61 → 0.45 ms | 82.66× / 88.44× | 99.41% |
| Bulma | 59.06 → 0.72 ms | 117.31 → 1.76 ms | 82.55× / 66.51× | 99.41% |
| Font Awesome | 3.97 → 0.10 ms | 3.72 → 0.08 ms | 40.81× / 47.02× | 98.90% |

The stock evaluator with the same session also improved by 46.79–176.40×. Most of the benefit comes from reusing framework output. The ordinary cold compiler remains necessary. In run A an empty session took 28.94 ms versus 28.60 ms for a direct Bootstrap build, 65.48 ms versus 58.30 ms on Bulma and 3.74 ms versus 4.22 ms on Font Awesome. Filling the cache added 0.07–0.31% retired instructions. Wall times varied substantially between pairs and CPUs on this host, so small differences and the precise speedup factors are uncertain.

[Run A](edit.json) includes all controls on CPU 9. [Run B](edit-confirm.json) repeats the edit comparisons on CPU 5. The rows labeled `stock-edit` compare the stock evaluator with and without the session. The `edit` rows use the scalar build on both sides. The `fill` rows compare a normal full compilation with a new empty session. The `scalar` rows compare ordinary full compilations with experiment 07's hybrid as the baseline.

### How much application code changes?

The [size sweep](../../tools/edit_scale.py) changes a global spacing variable used by **every** rule following Bulma. The independent application section is parsed, evaluated and serialized again on every edit. Savings shrink as that section grows.

| Application rules | Full → edit on CPU 9 | Speedup | Full → edit on CPU 5 | Speedup |
|---:|---:|---:|---:|---:|
| 40 | 87.12 → 1.10 ms | 79.50× | 77.86 → 1.03 ms | 75.71× |
| 400 | 62.50 → 1.23 ms | 50.99× | 93.78 → 2.04 ms | 46.03× |
| 4,000 | 67.80 → 6.44 ms | **10.54×** | 87.75 → 7.46 ms | **11.76×** |
| 10,000 | — | — | 105.39 → 26.69 ms | **3.95×** |

[First sweep](edit-scale.json) · [Repeat with 10,000 rules](edit-scale-confirm.json). The last size was added after the first run. These measurements bracket the tenfold target for this generated application only. Different rule complexity, import graphs and storage can change the crossover.

### Scalar caching without a persistent session

The [numeric and string fixture](../../incremental/scalars.scss) does 1,024 calls to a three-parameter function and constructs string labels. With 16 distinct numeric inputs the function body was skipped 1,008 times and full compilation took 0.90–0.92 ms versus 5.08–5.12 ms for experiment 07. With 1,024 distinct numeric inputs it had zero hits and retired instructions rose 1.4–1.8%.

[Call counts](edit-counts.json) explain the difference on real frameworks. Bulma's existing color cache still served 9,834 calls. The new path saved only 174 of 537 remaining calls to `powerNumber`. Bootstrap and Font Awesome recorded no eligible calls. Adding scalar keys provided no consistent full-build gain on those frameworks. The new keys remain experimental.

### When can a session reuse CSS?

1. A session has a fixed entry URL, filesystem resolver and output style. The first line must parse as one explicitly namespaced, unconfigured `@use`. The restricted ASCII application section may contain local variables, plain rules, declarations, arithmetic, lists and calls to previously declared local functions with simple bodies.
2. On an empty session, the driver compiles the application section separately and the original entry as a whole. It caches a prefix only when the nonempty standalone output starts with a class rule and matches the exact end of the whole output. The importer copies its trace with arena allocation paused. Calls to Sass random-number or unique-ID generators veto storage.
3. On an edit, the driver parses the guard again and compiles the new application section. If the header and dependency graph still match, it appends the new CSS to the saved prefix. A failed check goes back through full compilation. This includes namespace references, `as *`, `@extend`, interpolation and other unsupported shapes. Equal file length and timestamps are insufficient for reuse.

This is a CSS-only prototype for a stable local filesystem during each update. It suppresses warnings on every timed path and provides no source maps, custom importers, host functions or replay of diagnostics. Re-reading the graph includes real filesystem work on a warm OS cache. The session keeps both dependency texts and the CSS prefix in memory. Concurrent filesystem mutation and full sass-spec compatibility remain untested.

## Checks

The [edit harness](../../tools/edit_bench.py) exercises the stock evaluator, experiment 07's hybrid and the scalar extension. Each sees the original, an edit and a revert in expanded and compressed styles on eight cases. Outputs are compared with a fresh, unmodified sasso build. The 16 input versions are also compiled with Dart Sass 1.104.1 in both styles. The only allowed difference is the existing four extra two-space indents in compressed Bootstrap's license banner.

The invalidation tests change a local function, a captured global and a transitive partial, preserve timestamps across an equal-length edit, add and remove a higher-priority partial, change namespaces and exercise unsupported forms and volatile built-ins. [Framework checks](../../tools/edit_files.py) modify a real variable in a temporary copy of each package, then verify the edit and revert against fresh sasso output. The [scale harness](../../tools/edit_scale.py) checks every input in both styles against stock and Dart Sass. The scalar build passed 227 upstream compiler unit tests with one ignored.

## Reproduce

Use a sibling checkout of sasso containing the pinned commit or set `SASSO_DIR`. The setup uses the repo's Rust toolchain, GNU Make 4.3+, Python 3.12+, Node and npm. Use available logical CPU IDs. Omit `RUNTIME_PERF=1` if Linux perf is unavailable.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bootstrap@5.3.8 bulma@1.0.4 @fortawesome/fontawesome-free@6.7.2
make -j5 test-edits test-edits-units
RUNTIME_PERF=1 make bench-edits BENCH_ARGS="--cpu 9 --rounds 3"
EDIT_CONFIRM=1 RUNTIME_PERF=1 make bench-edits BENCH_ARGS="--cpu 5 --rounds 3"
RUNTIME_PERF=1 python3 tools/edit_scale.py --bench --cpu 9 --rounds 3
EDIT_CONFIRM=1 RUNTIME_PERF=1 python3 tools/edit_scale.py --bench --cpu 5 --rounds 3
```

Measured 2026-12-19 on a shared Ryzen AI MAX+ 395 using Rust 1.100.1 and [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). The [driver](../../incremental/driver.rs) holds the two entry texts in memory. Each process primes once, then alternates inputs starting with the edit. For the fill control it creates an empty session every time. Warm measurements assert that every timed operation hits. Timers include dependency validation and construction of the output string. They exclude editor or watcher overhead, reading the entry file and writing CSS to disk. Every path uses ScopedAlloc. The [ABBA harness](../../tools/runtime.py) reports six process samples per side and estimates retired user instructions per compilation by differencing two perf runs. Raw reports are written to `build/`.
