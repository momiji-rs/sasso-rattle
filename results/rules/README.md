# Experiment 09 · Recompile only the rules that read a changed value

**A margin edit affecting 100 of 10,000 generated rules was 51.05–72.21× faster than full compilation with a warm session.** A change reaching every rule was 5.05–5.93× faster. The cost of loading the framework dominates when its inputs change. The strongest evidence is a pair of edits with identical output and identical rule counts. Switching saved colors took 1.57–2.11 ms. Rebinding a module member took 83.89–99.49 ms.

These numbers measure edits in one process. Filling the cache took about 12% more user instructions than compiling the file directly. The [previous experiment](../incremental/README.md) could only reuse the framework when application code never read its members.

## Same CSS, different work

The [generated application](../../tools/rule_bench.py) loads Bulma 1.0.4, calls its `powerNumber(2, 3)` function and uses its colors. All 10,000 class rules read a shared spacing value via a function. The first 1,000 go through a second function. The first 100 also read a margin and a color. Both color edits turn those same 100 rules from blue to red. The harness requires their complete outputs to match byte for byte in both styles.

```scss
$blue: vendor.$blue;
$red: vendor.$red;
$factor: vendor.powerNumber(2, 3);
$ink: $blue;
```

* Changing `$ink` to read `$red` keeps the module and its captured values intact.
* Changing the first assignment to read `vendor.$red` changes the input to the module evaluation. This prototype reruns Bulma to recover the new bindings. Comparing the resulting values still saves 9,900 rule evaluations.

| Change | Rules evaluated | Baseline → session A (ms) | Baseline → session B (ms) | Speedup A / B | Instruction change A / B |
|---|---:|---:|---:|---:|---:|
| One property | 1 | 72.82 → 0.91 | 119.86 → 1.89 | 79.74× / 63.27× | -99.1% / -99.1% |
| Margin variable | 100 | 76.85 → 1.06 | 120.65 → 2.36 | 72.21× / 51.05× | -98.8% / -98.8% |
| Shared function | 1,000 | 82.68 → 2.27 | 113.87 → 4.14 | 36.40× / 27.50× | -97.0% / -97.0% |
| Global spacing | 10,000 | 78.01 → 13.16 | 123.96 → 24.55 | 5.93× / 5.05× | -82.1% / -82.1% |
| Choose a saved color | 100 | 109.53 → 1.57 | 113.15 → 2.11 | 69.69× / 53.64× | -98.8% / -98.8% |
| Change a module binding | 100 | 90.92 → 83.89 | 119.06 → 99.49 | 1.08× / 1.20× | -15.2% / -15.2% |
| Fill | 10,000 | 108.59 → 123.86 | 116.87 → 129.46 | 0.88× / 0.90× | +12.2% / +12.2% |
| Discard → keep rows | 10,000 → 100 | 20.91 → 1.17 | 25.58 → 2.01 | 17.94× / 12.73× | -95.7% / -95.7% |

The two controls use the same 100-rule margin edit. **Fill** creates an empty session on each iteration, including the cost of checking each rule and building the dependency table. **Discard** keeps the loaded module, clears the rows, then reconstructs all rule metadata and CSS. Its baseline includes that reconstruction cost. The other rows use complete compilation in the same binary as their baseline.

With Bulma already loaded, keeping the rule cache cut the cost of the margin edit by **12.73–17.94×** relative to rebuilding every row. Wall times varied across the shared machine. The corresponding reduction in user instructions was 95.7% in both runs. The next experiment should separate access to a module's exported variables from evaluation of its CSS, so selecting a different export can reuse the loaded module.

[Run A](rules.json) · [Run B](rules-confirm.json) · [Expanded counts](rules-checks.json) · [Compressed counts](rules-checks-c.json)

## What survives an edit?

1. The [planner](../../rules/plan.rs) assigns one bit to each variable and function. It records direct reads in expressions, including calls, and handles a parameter shadowing a global. Definitions can only read earlier entries. One pass propagates changes through the new dependency graph. A change in name, kind or position that changes the definition layout clears all rows.
2. The [session](../../rules/session.rs) keeps the CSS emitted before a marker rule and copies selected Sass values out of the arena. It supports numbers with at most one simple unit, booleans, strings and colors. Comparisons preserve bits, units, quotation, authored color spelling and modern color channels. A fresh evaluator receives detached copies of these values. No evaluator or closure survives.
3. The [import recorder](../../incremental/edit.rs) rechecks every recorded resolution and file on every update. When an import or the binding block changes, the session rebuilds the library and compares its new scalar values. For local edits, a changed definition conservatively invalidates its readers even if it computes the same value.
4. Each row stores its source, dependency bits and CSS. The session compares source lines by position, batches affected rules into one evaluator run and emits each resulting rule separately. It still scans the application and returns a complete CSS string of about 1 MB. Inserting a rule near the top can invalidate all following positions.

## Scope and checks

This Rust experiment uses a disposable copy of [experiment 07's hybrid compiler](../builtins/README.md). It accepts one explicit, unconfigured, named `@use`, a block of scalar bindings from that module, local variables, single-argument functions with a single return expression, and flat class rules. The entry uses one statement per ASCII line with at most 128 definitions. Direct module access inside rules, nesting, `@extend`, unsupported values, detected random or unique-ID calls and other failed guards clear the session and invoke full compilation. The prototype measures CSS only. It suppresses warnings, omits source maps and assumes files remain stable during each update.

[Tests](../../tools/rule_bench.py) compare the initial entry and six edits against unmodified sasso and Dart Sass 1.104.1, then verify session output, reversions and exact reevaluation counts in expanded and compressed modes. Additional tests against sasso cover dependency rewiring, shadowing, the 128-bit boundary, scalar representation, fallbacks and a [four-rule app](../../rules/app.scss). In a temporary Bulma copy, editing the blue variable or the body of `powerNumber` rebuilt the library and two rules each. Adding an unrelated variable rebuilt the library and zero rules. The compiler unit suite passed 227 tests with one ignored. These checks cover the fixtures only.

A [longer check](../../tools/rule_stress.py) alternated all six edits with their reversions for 50 cycles. All 600 expanded outputs matched stock CSS. [Process RSS](rules-memory.json) measured 80.3 MiB after filling the session, 82.3 MiB at edit 60 and 82.4 MiB at edit 600. This includes the compiler and allocator. It does not isolate cache size or establish a memory bound.

A debug build crashed during repeated compilation with the scoped allocator. The pinned compiler's debug selector checks retain keys in thread-local maps across arena resets. The [experimental driver](../../rules/driver.rs) uses the system allocator in debug and test builds. The four-rule smoke test then passed in both styles. Timed release builds use `ScopedAlloc` with debug assertions off. No upstream files were changed.

## Reproduce

Use a sibling checkout of [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a) containing the pinned commit or set `SASSO_DIR`. Use GNU Make 4.3+, Python 3.12+, Node, npm and the repository's Rust toolchain on Linux. Adjust the CPU IDs as needed. Omit `RUNTIME_PERF=1` when perf counters are unavailable.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4
make -j4 test-rules test-rules-units
python3 tools/rule_stress.py
RUNTIME_PERF=1 make bench-rules BENCH_ARGS="--cpu 9 --rounds 3"
RULE_CONFIRM=1 RUNTIME_PERF=1 make bench-rules BENCH_ARGS="--cpu 5 --rounds 3"
```

Measured 2026-12-19 on a shared Ryzen AI MAX+ 395 with Rust 1.100.1. The [harness](../../tools/runtime.py) interleaves six process samples per side in ABBA order. Each process primes once and starts timing on the edited entry, alternating back when the calibrated count exceeds one. The timer covers expanded CSS construction and dependency validation. Reading the entry, process startup and writing CSS are excluded. The instruction estimate subtracts two runs of `perf stat` to remove startup and priming. Raw JSON uses `stock_us` for the baseline column, including the discard control. The measurements describe this generated workload and persistent process only.
