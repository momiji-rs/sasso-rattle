# Experiment 11 · String templates in a single full compilation

**Bulma compiled in 89.60–93.29 ms in a fresh process**, down from 180.30–198.01 ms with stock sasso. The new template plan ran on top of [experiment 07's hybrid evaluator](../builtins/README.md). The plan itself added a 1.19–1.23× speedup over that evaluator in the fresh-process runs. Every invocation read the entry and evaluated all modules. No parsed inputs, module snapshots, previous CSS or function results crossed the process boundary.

This is still well short of a general 10× improvement. Only Bulma used the new path among the three frameworks. The engine is a Rust prototype in a disposable copy of [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a).

## Fresh process per compile

The [process harness](../../tools/template_process.py) starts the experiment's small Rust driver once per data point. It times process startup, entry and dependency reads, compilation, a write to the null device and process exit. Each cell reports the median of ten processes. The four engines run in alternating forward and reverse order. The OS file cache was left intact. This measures one-shot compilation with a warm filesystem. It excludes the full sasso CLI's argument handling and writing a real CSS file.

| Input | Run | Stock ms | Hybrid ms | Plan ms | Both ms | Stock / plan | Hybrid / plan |
|---|---|---:|---:|---:|---:|---:|---:|
| Bulma | A | 180.30 | 106.78 | 89.60 | 77.24 | 2.01× | 1.19× |
| Bulma | B | 198.01 | 114.32 | 93.29 | 93.26 | 2.12× | 1.23× |
| Bootstrap | A | 86.02 | 73.51 | 69.69 | 65.70 | 1.23× | 1.05× |
| Bootstrap | B | 81.30 | 73.70 | 71.50 | 69.05 | 1.14× | 1.03× |
| Font Awesome | A | 11.05 | 13.69 | 13.07 | 12.50 | 0.85× | 1.05× |
| Font Awesome | B | 12.63 | 11.41 | 11.44 | 12.08 | 1.10× | 1.00× |
**Plan** adds the template optimization to the hybrid build. **Both** also forces the compiler to inline `Value::without_slash`. We would keep the plan alone. Forced inlining added instructions across the frameworks and showed no consistent time benefit in isolation.

Separate memory runs sampled process high-water RSS after one compile and verified the complete output. On Bulma the medians were 108.0–108.1 MiB for stock, 75.5–75.6 MiB for hybrid and 72.1–72.2 MiB for the plan. On Bootstrap the plan used 44.2 MiB compared with 41.5–41.6 MiB for stock. Font Awesome stayed around 12 MiB. [Process samples A](template-process-9.json) and [B](template-process-5.json) include the three memory readings per engine.

## What the optimizer does

The [plan](../../templates/plan.rs) is built lazily for one lexical function and lives only until the end of that compilation. Once arguments have been evaluated in the caller, a plan writes literal text, positional arguments and live module members into a single buffer. It can also combine two function bodies when a wrapper forwards its parameters in order to a string builder and returns CSS `var()` around the interpolated result. The wrapper skips two scope setups and the intermediate strings. The checked input names are parameters and language constructs. No framework names or precomputed answers appear in the optimizer.

The check accepts up to eight parameters with literal string defaults. It rechecks helper identity and a possible user override of `var` on every fused call. Namespace reads follow the current module value, including forwarding and reassignment. A changed function, unsupported body, named argument, failed interpolation or a fused string requiring special escaping returns to ordinary evaluation with the arguments already evaluated. Host functions, source maps, plain CSS and supports declarations bypass the new path.

[Untimed counters](template-counts.json) recorded 11,854 combined calls in Bulma and 5,620 direct template returns. This accounts for all 17,474 `buildVarName` calls observed in experiment 07. Bootstrap and Font Awesome recorded zero. Their timing fluctuations cannot be credited to executing a template plan.

## Compiler-only comparisons

The [timing harness](../../tools/template_bench.py) uses the same in-memory entry repeatedly within a process. Each compilation gets a fresh importer, parser, evaluator and arena scope, including the cost of constructing the plans. The first compilation primes the process outside the timer. Each side has six interleaved ABBA samples. All rows compare the hybrid evaluator with the indicated change except **Stock → both**, which starts from unmodified sasso.

| Input | Change | Speedup A / B | User instructions A / B |
|---|---|---:|---:|
| Bulma | Template plan | 1.44× / 1.25× | -17.52% / -17.52% |
| Bulma | Forced inline | 0.98× / 0.96× | +0.36% / +0.36% |
| Bulma | Both | 1.29× / 1.18× | -17.31% / -17.31% |
| Bulma | Stock → both | 2.03× / 2.32× | -60.59% / -60.59% |
| Bootstrap | Template plan | 1.03× / 1.11× | +0.04% / +0.04% |
| Bootstrap | Forced inline | 1.03× / 0.92× | +0.72% / +0.72% |
| Bootstrap | Both | 1.05× / 0.97× | +0.75% / +0.75% |
| Bootstrap | Stock → both | 1.35× / 1.37× | -34.15% / -34.15% |
| Font Awesome | Template plan | 0.84× / 1.22× | +0.01% / +0.01% |
| Font Awesome | Both | 0.81× / 0.95× | +0.42% / +0.42% |
| Font Awesome | Stock → both | 0.97× / 0.95× | -1.49% / -1.49% |
| 5,000 calls | Template plan | 4.93× / 4.55× | -72.84% / -72.83% |
| 5,000 calls | Both | 5.18× / 4.59× | -72.67% / -72.67% |
| 2,000 declarations | Template plan | 3.91× / 4.17× | -64.65% / -64.65% |
| 2,000 declarations | Both | 3.85× / 3.52× | -64.44% / -64.44% |
The [5,000-call loop](../../templates/tokens.scss) emits only the final value. The second synthetic workload emits all 2,000 declarations. Both use different inputs on every iteration. These focused tests measure repeated template evaluation and should not be extrapolated to an entire project.

[Run A](template.json) and [run B](template-confirm.json) use medians and report user instructions by differencing two perf runs. The plan removed 17.52% of the hybrid evaluator's instructions on Bulma in both runs. Forcing the inline on its own added 0.36% on Bulma and 0.72% on Bootstrap. [Hybrid](template-profile-hybrid.json) and [plan](template-profile-plan.json) cycle samples show several remaining costs in expression evaluation, value handling, module dispatch and hash table access. The samples measure shares of different totals.

## Validation and reproduction

All four experimental builds matched the stock driver's CSS and stderr on 22 inputs in expanded and compressed mode. The checks compare CSS against Dart Sass 1.104.1, with the known four extra two-space indents in compressed Bootstrap's first license comment. No other difference is allowed. The [guards](../../templates/guards.scss) include helper and CSS function replacement, module mutation, named and spread arguments, escaped newlines and non-ASCII text. An [additional matrix](../../tools/template_matrix.py) checks 324 value pairs in both styles, including reordered arguments and forwarded variables. The combined build passed 227 upstream compiler unit tests with one ignored. The checks do not establish full Sass compatibility.

Measured 2026-12-19 on a shared Ryzen AI MAX+ 395 with Rust 1.100.1 and ScopedAlloc. Use GNU Make 4.3+, Python 3.12+, Linux, Node, npm and the repository toolchain. Use a sibling sasso checkout containing the pinned commit or set `SASSO_DIR`. Adjust logical CPUs as needed. Without perf, omit `RUNTIME_PERF=1` and the profile step.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j4 test-templates test-templates-units
python3 tools/template_matrix.py
RUNTIME_PERF=1 make bench-templates BENCH_ARGS="--cpu 9 --rounds 3"
TEMPLATE_CONFIRM=1 RUNTIME_PERF=1 make bench-templates BENCH_ARGS="--cpu 5 --rounds 3"
python3 tools/template_process.py --cpu 9 --rounds 5
python3 tools/template_process.py --cpu 5 --rounds 5
python3 tools/template_profile.py
```
