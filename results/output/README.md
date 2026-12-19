# Experiment 15 · Selector filtering, mixin specialization and CSS output

**Prioritize the selector filter and the mixin plan.** Together they reduced user-mode instructions by **14.55% on Bootstrap** and **8.65% on Bulma** compared with the previous optimizations in the same executable. The extra declaration buffer saved some memory on long blocks, but increased instruction counts on every expanded input tested.

With one fresh process per compilation, the two recommended changes plus all earlier optimizations measured **1.45–1.52×** on Bootstrap and **2.26–2.40×** on Bulma relative to stock sasso. These results still fall short of a tenfold improvement on either framework.

## Where the time went

The [instrumented experiment 14 compiler](../../tools/output_profile.py) measured seven fresh compilations per entry on CPU 9. Each cell is the median fraction of the instrumented compile. The totals include probe overhead and the regions overlap. The rows are useful for choosing experiments, and should not be summed into a cost model.

| Expanded input | Mixin arguments | Mixin frame | Rule selectors | Declarations | Apply extensions | Final CSS writer |
|---|---:|---:|---:|---:|---:|---:|
| Bootstrap 5.3.8 | 0.28% | 3.82% | 5.32% | 11.65% | **23.15%** | 4.57% |
| Bulma 1.0.4 | 4.76% | 1.93% | 4.44% | 6.42% | **15.15%** | 4.62% |
| Font Awesome 6.7.2 | 0.01% | 0.08% | 10.57% | 18.28% | 2.91% | 5.68% |
| Generated large | 0.15% | 0.37% | 15.94% | 35.96% | 2.79% | 10.54% |
| Extension stress test | 0.00% | 0.00% | 1.21% | 1.89% | 86.85% | 2.46% |

[Raw phase samples and mixin counts](output-profile.json) include a nested timer for writing individual CSS values. Mixin frame time covers capturing content, entering the lexical scope, binding parameters and leaving the scope. It excludes the body. Selector time covers interpolation through validation, nesting and the rule's scope push. Applying extensions is a separate post-evaluation pass. The final writer walks the resulting output tree. No phase timers are present in the comparison executable.

## Three changes in one executable

All modes retain [experiment 14](../functions/README.md)'s native loops, function specialization and direct argument reads. The `base` mode disables the three changes below. The `pair` mode combines selector filtering with mixin specialization. The `all` mode also enables declaration buffering.

### Filter unrelated selectors

The [selector index](../../output/selector.rs) records class, ID and type targets for each extension plan. A single canonical ASCII selector can bypass parsing and rewriting if none of its tokens match. The scan distinguishes a class, an ID and an element with the same name. Placeholder tokens, escapes, selector lists, functional pseudos and unsupported syntax take the general path. An unsupported target disables filtering for that plan. The original extension closure, module visibility checks, media checks and matching algorithm remain in place.

The [counters](output-counts.json) recorded **2,036 of 2,544** candidate lists skipped on Bootstrap and **1,550 of 1,950** on Bulma. Only 79 of 142 could skip work in the extension stress test. The filter helps most when many rules share a scope with unrelated extensions.

### Specialize a declaration mixin

A [closure-local plan](../../output/path.rs) recognizes a two-statement mixin. A pure template helper constructs a property name, then the mixin emits that name and one interpolated argument. The caller evaluates arguments once. The fast path binds by position, supports literal quoted defaults, resolves the current helper on every call and stamps the declaration with its defining file. Named arguments, content blocks, unsupported expressions and contexts fall back to ordinary evaluation.

Bulma called `register-var` **5,616** times. The plan handled all of them. Bootstrap had no matching mixin. The [batch fixture](../../output/batch.scss) calls a matching mixin 5,000 times inside one rule.

### Write consecutive declarations together

The [writer](../../output/path.rs) appends ordinary declarations directly to a shared string inside a rule. This replaces multiple declaration items and their individual value strings with one run. It retains the final declaration's source position for trailing comments. The expanded serializer adds indentation at the final nesting depth. The compressed serializer keeps its normal separator handling between items. Empty values and expanded multiline text roll back to normal emission. Literal custom properties, source-mapped declarations and declarations outside style rules keep their normal representation.

The rule tree remains available for bubbling, `@extend` and media handling. This experiment measures partial direct emission. Streaming an entire stylesheet to the caller before those passes finish would require handling later changes to selectors and rule order.

## Comparative results

Ratios divide the median baseline time by the candidate median for CPU 9 / CPU 5. Above 1× means faster. The final column reports the approximate change in user instructions relative to the same baseline. Both runs agreed within 0.01 percentage points.

| Input | Change | Speedup A / B | Instructions |
|---|---|---:|---:|
| Bootstrap | Selector filter | 1.30× / 1.23× | −14.55% |
| Bootstrap | Write runs | 1.03× / 0.98× | +0.18% |
| Bootstrap | Pair | **1.15× / 1.19×** | **−14.55%** |
| Bootstrap | All | 1.10× / 1.09× | −14.37% |
| Bootstrap, compressed | All | 1.20× / 1.09× | −14.65% |
| Bulma | Selector filter | 1.06× / 1.10× | −4.23% |
| Bulma | Mixin plan | 0.94× / 1.09× | −4.42% |
| Bulma | Write runs | 1.06× / 1.04× | +0.03% |
| Bulma | Pair | **1.10× / 1.12×** | **−8.65%** |
| Bulma | All | 1.12× / 1.17× | −8.62% |
| Bulma, compressed | All | 1.07× / 1.12× | −9.13% |
| Font Awesome | All | 0.96× / 0.94× | +0.57% |
| Generated large | All | 0.94× / 1.00× | +1.96% |
| Extension stress test | Selector filter | 1.04× / 1.22× | −6.90% |
| 5,000 includes | Mixin plan | 1.96× / 1.86× | −46.15% |
| 5,000 includes | All | 1.89× / 1.94× | −45.72% |
| 5,000 includes, compressed | All | 2.15× / 2.43× | −49.04% |

The batch collapses 5,000 declaration items into one run. Bootstrap still needs 2,364 runs for 4,200 declarations. Font Awesome needs 2,038 runs for 2,146 declarations. The extra storage and line splitting have little opportunity to pay off on short blocks.

[Run A](output.json) and [run B](output-confirm.json) report six interleaved ABBA samples per side and reverse the expanded candidate order on the second CPU. The raw `stock_us` field denotes the same binary in `base` mode. Each iteration uses a new compiler and importer. Import reads, evaluation, serialization and dropping the result are timed. Reading the entry file, starting the process and one priming compile are excluded. Retired user instructions are differenced across two perf runs to discount startup and priming. Host load was high, so small differences in elapsed time are especially uncertain.

## One fresh process per compilation

[CPU 9](output-process-9.json) and [CPU 5](output-process-5.json) each ran six processes per mode and input in alternating order. These expanded measurements include startup, entry and import reads, CSS output to a null sink and shutdown with warm filesystem caches. Raw times are in microseconds. The [process harness](../../tools/output_process.py) also sampled Linux VmHWM in three separate processes per mode after each compile finished. Each RSS column gives the median in MiB on CPU 9 / CPU 5.

| Input | Pair vs experiment 14 | Pair vs stock | Experiment 14 RSS | Pair RSS | All RSS |
|---|---:|---:|---:|---:|---:|
| Bootstrap | 1.18× / 1.14× | 1.52× / 1.45× | 38.41 / 38.40 | **28.28 / 28.20** | 28.29 / 28.26 |
| Bulma | 1.07× / 1.17× | 2.26× / 2.40× | 63.06 / 63.01 | **57.07 / 57.00** | 56.63 / 56.67 |
| Font Awesome | 1.07× / 0.98× | 0.99× / 0.98× | 11.53 / 11.50 | 11.57 / 11.43 | 11.65 / 11.61 |
| Generated large | 0.91× / 0.96× | 0.95× / 1.04× | 15.54 / 15.55 | 15.58 / 15.55 | 16.03 / 16.02 |
| 5,000 includes | 1.51× / 1.35× | 1.75× / 1.34× | 7.05 / 7.15 | 7.34 / 7.43 | 6.41 / 6.54 |

The [independent instruction control](output-control.json) compared the actual preceding executable, the new executable and unmodified sasso. The pair used 14.50% fewer instructions on Bootstrap and 8.57% fewer on Bulma than experiment 14. Against stock the reductions were 51.38% and 64.82% respectively. These cumulative comparisons include the different Rust build settings used by the earlier experiments. Stock uses thin LTO, while the native-function driver links separate Rust archives. The same-executable comparison above isolates this round's changes.

The generated large case had zero selector or mixin hits. Its pair used 0.18% more instructions than the previous executable and lost elapsed time in both fresh-process runs. Font Awesome also had zero hits. Neither input justifies enabling the new paths for its own sake.

## Correctness

The [comparison harness](../../tools/output_bench.py) checked CSS and stderr against unmodified sasso 0.23.3 in six modes across 29 inputs and both styles. All matched. Dart Sass 1.104.1 provided the CSS oracle. Three of the 58 input/style pairs have specific differences in the pinned sasso baseline, checked explicitly.

- Compressed Bootstrap indents four banner lines by two extra spaces.
- In the [mixed fixture](../../output/guards.scss), a dynamically named custom property interpolates `null`. Dart Sass 1.104.1 on 2026-12-19 retained `--prefix-b: ;` in expanded output and `--prefix-b:;` in compressed output. Stock sasso dropped both. All modes preserve stock behavior here. No other bytes are normalized on this fixture.

A [separate matrix](../../tools/output_matrix.py) constructs 1,348 rules with early and late registrations, similarly named targets, descendants, compounds, placeholders, selector lists and functional pseudos. Both styles matched Dart Sass and stock sasso without adjustments in all modes. The [matrix counters](output-matrix.json) recorded 512 skips among 1,344 candidates. The compiler unit suite passed 228 tests with one ignored. These checks do not cover the full sass-spec suite or source maps.

## Reproduce

Measured 2026-12-19 on a shared AMD Ryzen AI MAX+ 395. Use x86-64 Linux, GNU Make 4.3+, GNU patch, Python 3.12+, Node, npm, Rust 1.100.1 and a sibling checkout containing [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a) or set `SASSO_DIR`. Adjust CPU IDs as needed. Without perf permissions omit `RUNTIME_PERF=1` and skip the final control.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j3 output build/function-run build/output-profile
make profile-output BENCH_ARGS="--cpu 9 --rounds 7"
make test-output test-output-units
python3 tools/output_matrix.py
RUNTIME_PERF=1 make bench-output BENCH_ARGS="--cpu 9 --rounds 3"
OUTPUT_CONFIRM=1 RUNTIME_PERF=1 make bench-output BENCH_ARGS="--cpu 5 --rounds 3"
for cpu in 9 5; do
  python3 tools/output_process.py --cpu "$cpu" --rounds 3
done
python3 tools/output_control.py --cpu 9
```
