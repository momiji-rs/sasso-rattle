# Experiment 10 · Change a module binding without recompiling the framework

**Switching Bulma colors fell from 73.99–77.46 ms to 1.11–1.30 ms**, a 59.43–66.88× speedup over the previous warm session. The framework files stayed unchanged. Both runs cut user instructions by 98.5%. A new argument that affected all 10,000 rules still required 14.92–15.71 ms, a 6.28–6.80× speedup over the previous session.

This is an incremental improvement for repeated edits in a single process. Initial cache construction still evaluates the full framework. The export snapshot added less than 0.4% to the user instructions for filling the previous cache on these two frameworks.

## Two sessions, same edit

The [generator](../../tools/module_bench.py) puts 10,000 generated class rules after a single named `@use`. The Bulma 1.0.4 color case is the expensive binding edit from [experiment 09](../rules/README.md). Both versions update the same 100 rules. This time the application still edits the reference to the exported variable itself.

```diff
-$blue: vendor.$blue;
+$blue: vendor.$red;
```

The next case switches to `vendor.$green`, which the entry has never read. A function case changes the arguments of Bulma’s `powerNumber` in a margin used by 100 rules. A second changes the factor used in every width. Bootstrap 5.3.8 supplies a separate test of switching from blue to orange. The local margin control keeps the module bindings unchanged.

| Comparison | Run A (ms) | Run B (ms) | Speedup A / B | Instructions A / B |
|---|---:|---:|---:|---:|
| Bulma blue → red | 77.46 → 1.30 | 73.99 → 1.11 | 59.43× / 66.88× | -98.53% / -98.53% |
| Bulma blue → unused green | 91.04 → 1.66 | 66.73 → 1.17 | 54.83× / 56.95× | -98.53% / -98.53% |
| New arguments, 10,000 widths | 101.50 → 14.92 | 98.69 → 15.71 | 6.80× / 6.28× | -82.32% / -82.32% |
| Local margin control | 1.04 → 1.05 | 1.24 → 1.57 | 0.99× / 0.79× | +0.28% / +0.29% |
| New arguments, 100 margins | 85.61 → 1.49 | 64.72 → 1.17 | 57.43× / 55.36× | -98.49% / -98.49% |
| Bootstrap blue → orange | 43.49 → 1.00 | 53.39 → 1.43 | 43.47× / 37.39× | -97.78% / -97.78% |
| Fill, Bulma | 114.28 → 124.41 | 82.72 → 76.62 | 0.92× / 1.08× | +0.17% / +0.17% |
| Fill, Bootstrap | 94.78 → 87.62 | 69.69 → 73.46 | 1.08× / 0.95× | +0.28% / +0.29% |
| Full → session, Bulma color | 113.15 → 1.64 | 100.53 → 1.79 | 68.81× / 56.18× | -98.75% / -98.75% |
| Full → session, 10,000 widths | 77.33 → 11.66 | 87.63 → 14.53 | 6.63× / 6.03× | -82.06% / -82.06% |

The first six rows compare **two primed sessions**, the rule cache from 09 and that same cache with an export snapshot. The fill controls start with empty sessions on both sides. The last two rows compare full compilation in the new binary against its primed session. The underlying compiler is the Rust hybrid from [experiment 07](../builtins/README.md).

The local-only control was slower in run B. A [longer control](../../tools/module_control.py) with 24 process samples per side gave [1.13× on CPU 9](modules-control-9.json) and [0.89× on CPU 5](modules-control-5.json). User instructions rose about 0.29% on both. Wall time varied in both directions, including on the fill controls. There is no consistent benefit for these cases.

[Run A](modules.json) · [Run B](modules-confirm.json) · [Rebuild counts and CSS sizes](modules-checks.json) · [Process memory](modules-memory.json)

## What the session keeps

* **Module CSS and import trace.** The session retains experiment 09's emitted prefix and rechecks resolutions, source bytes, syntax and source map URLs. A changed header or dependency still rebuilds the entire library. The existing dependency masks limit which application rules need to run afterward.
* **Public values.** The [export collector](../../modules/exports.rs) follows the native evaluator’s lookup through `@forward`, including live reassignment. It copies supported numbers, strings, booleans and colors onto the system heap while arena allocation is paused. A switch to an unused export can hit immediately.
* **Function definitions.** The [build script](../../tools/module_source.py) records the parser’s source slice for each function. The collector accepts a restricted subset of functions whose bodies pass the [lexical checker](../../builtins/memo.rs) with user helpers disabled. It stores their text, original name and built-in namespace aliases. The session keeps no compiled closures, live environments or arena pointers.
* **Binding values.** An unchanged call can reuse its prior scalar result. On a changed call, [rebinding](../../modules/snapshot.rs) parses the saved definition in a fresh evaluator, checks it again and invokes it with the new literal arguments. The evaluator copies out the result before its arena resets. This is actual execution of the function on a new input.
* **Application rows.** The [rule session](../../rules/session.rs) compares new values with old ones and propagates invalidations. Two different exports with identical values can reuse all rows. It still scans all rule lines and returns the entire CSS string.

A changed binding block is eligible only if the previous block and the new block are both covered. An earlier call that wrote a global could leave the final value different from the one seen by an earlier assignment. Missing exports, unsupported functions and failed replay trigger ordinary module evaluation. A failed session guard triggers full compilation. This prototype retains the restricted, CSS-only application syntax from experiment 09, including at most 128 definitions, one statement per ASCII line and flat class rules. Diagnostics and source maps are outside the comparison.

## Verification

The [differential suite](../../tools/module_bench.py) checks both sessions against unmodified sasso 0.23.3 before and after each edit and on revert. It checks actual rule and module rebuild counts and rejects edits that leave the CSS unchanged. Both styles were checked against Dart Sass 1.104.1. The existing compressed Bootstrap license banner difference is allowed only by adding two spaces after each of four newlines in the first comment. The remainder must match exactly.

Additional tests cover forwarded names and live values, builtin aliases, reading and writing globals, an equal-value rebind, changes to a transitive file with the same timestamp and size, and adding or removing a higher-priority partial. Both builds passed 227 compiler unit tests with one ignored each.

The [stress run](../../tools/module_stress.py) cycled through ten distinct inputs changing a color and a function argument together. All 600 expanded outputs matched stock CSS. Every update rebuilt 100 application rules and zero libraries. Process RSS was 82,440 KiB after the initial build and 83,204 KiB at every sample from edit 10 through 600. These samples describe the whole process and do not establish a memory bound.

## Reproduce

Use a sibling checkout containing [the pinned sasso commit](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a) or set `SASSO_DIR`. Use Linux, GNU Make 4.3+, Python 3.12+, Node, npm and the repository's Rust toolchain. Adjust CPU IDs as needed and omit `RUNTIME_PERF=1` if counters are unavailable.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8
make -j4 test-modules-units test-rules-units modules
make test-modules
python3 tools/module_stress.py
RUNTIME_PERF=1 make bench-modules BENCH_ARGS="--cpu 9 --rounds 3"
MODULE_CONFIRM=1 RUNTIME_PERF=1 make bench-modules BENCH_ARGS="--cpu 5 --rounds 3"
RUNTIME_PERF=1 python3 tools/module_control.py --cpu 9 --rounds 12
RUNTIME_PERF=1 python3 tools/module_control.py --cpu 5 --rounds 12
```

Measured 2026-12-19 on a shared Ryzen AI MAX+ 395 with Rust 1.100.1. The [ABBA harness](../../tools/runtime.py) takes six samples per side and reports median elapsed time per update. The [driver](../../rules/driver.rs) primes once per process and starts with the changed input, alternating back when the calibrated count exceeds one. Both release builds use ScopedAlloc. The timer includes filesystem validation and construction of expanded CSS, excluding process startup and entry and output file I/O. The instruction delta uses two user-mode perf runs to subtract startup and priming. The JSON field `stock_us` denotes the baseline of each comparison.
