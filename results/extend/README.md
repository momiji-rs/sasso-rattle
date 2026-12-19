# Experiment 16 · When does indexing `@extend` pay off?

**Registration order changes which algorithm runs.** With 512 independent targets, moving the rules below the registrations made a full compile roughly ten times slower in the reference engine. The first index helped only when the rules came first. A second index for the opposite order brought the median on CPU 9 from **37.23 to 2.26 ms**. At 1,024 targets that second change alone measured **28.01–30.55×** across two runs.

Those are generated inputs. Bootstrap and Bulma never took the second shortcut. In the first experiment the combined changes saved **4.89% and 2.59%** of full-compile user instructions respectively. The best general candidate for these frameworks is the small dependency check that skips unrelated work.

## How we measured

This is a Rust experiment in a disposable copy of sasso 0.23.3. Both executables start from [experiment 15](../output/README.md)'s `pair` configuration, including all prior specializations. No Rattle code or persistent cross-compile cache is involved here.

Each timing covers an expanded SCSS compile with a fresh importer, including imports, parsing, evaluation, extension, serialization and disposal of the returned CSS. The entry string is already in memory. [The harness](../../tools/runtime.py) calibrates each mode, warms up each process, then alternates timed batches in ABBA order for three rounds. Each ratio divides the reference median by the candidate median, six samples per side. CPU 5 reverses the mode order for the first experiment and the workload order for the follow-up. The machine was shared. Small timing changes, especially on the controls, varied considerably. The tables also give the relative change in retired user instructions measured with `perf stat`, subtracting a shorter run to remove fixed costs.

The JSON field `stock_us` means the left side of a comparison in the **same executable**. The separate process controls below include the unmodified compiler.

## Where the time went

[Separate instrumentation](../../tools/extend_profile.py) recorded five fresh compilations per entry on CPU 9. Nested work is charged to its innermost region. The first column gives the extension pass as a fraction of compilation. The other columns are median fractions **within that pass**. They omit setup, scope traversal, checks and media validation. Clocks inside short functions perturb these estimates.

| Input | Extension pass | Derive extensions | Parse and filter | Dispatch | Apply batches | Fixpoint | Trim |
|---|---:|---:|---:|---:|---:|---:|---:|
| Bootstrap 5.3.8 | 18.6% | 3.0% | 20.3% | 26.3% | 3.9% | 31.4% | 0.9% |
| Bulma 1.0.4 | 12.9% | 11.0% | 17.0% | 15.6% | 2.3% | 19.4% | 19.1% |
| Extension stress | 89.7% | 18.6% | 1.1% | 5.7% | 42.6% | 0.6% | 22.3% |
| 32 chains of six | 89.6% | 55.8% | 0.9% | 5.0% | 20.2% | 2.1% | 3.8% |
| 512 repeated selectors | 84.3% | 0.6% | 5.6% | 11.6% | 65.5% | 0.0% | 14.6% |

[Raw clocks](extend-profile.json) include call counts. Parse and filter includes repacking results. Dispatch covers work inside `extend_selectors` outside its timed children. The observed framework shares make a tenfold overall gain from this pass alone implausible.

## First experiment · Schedule relevant batches and share results

The [source transformation](../../tools/extend_source.py) installs [three independent switches](../../extend/index.rs) in the existing evaluator and selector engine.

- **queue** adds the reverse direction to the existing dependency lookup. The upstream compiler already finds older extenders affected by a new registration. A second map from exact simple selectors to batch IDs now schedules work for each rule. A bitset preserves order and removes duplicate requests. Newly generated selectors can schedule only later batches. Pre-applied and foreign batches stay excluded. A local-only plan also skips the scan for foreign batches. The dedicated recursive pseudo path stays intact.
- **prune** uses the known targets to avoid pre-extending unrelated extenders. It also skips rewriting parsed rules without targets or placeholders, retaining typed selectors for canonical output. Functional pseudos stay on the ordinary path.
- **share** stores the sorted foreign registry once per plan and reuses a parsed result or a dropped rule for exact repeats. Each key includes raw text, line breaks and registration position. A plan belongs to one module scope in one compilation. Matching flags are shared and only move to true. The cache admits up to 1,024 keys per plan and lists of up to 16 selectors. Each hit still emits the current rule's own declarations.

`base` disables all three switches. `index` enables queue and prune, `compact` enables prune and share, and `both` enables all three.

| Input | Mode vs base | CPU 9 | CPU 5 | Instructions |
|---|---|---:|---:|---:|
| Bootstrap | prune | 1.02× | 1.04× | −4.79% |
| Bootstrap | both | 1.14× | 1.13× | −4.89% |
| Bulma | prune | 1.02× | 1.03× | −1.69% |
| Bulma | both | 1.03× | 1.08× | −2.59% |
| Font Awesome 6.7.2 | both | 0.99× | 0.87× | ~0% |
| Extension stress | both | 1.02× | 1.01× | −2.50% |
| Chains | both | 1.02× | 1.01× | −2.84% |
| 64 independent rules first | index | 1.34× | 1.12× | −14.63% |
| 256 independent rules first | index | 1.50× | 1.31× | −37.04% |
| 512 independent rules first | index | 1.61× | 1.54× | −53.89% |
| 4,096 independent rules first | index | 4.47× | 4.39× | −90.14% |
| 512 registrations first | both | 1.01× | 1.02× | −2.63% |
| 512 repeated selectors | share | 10.19× | 10.25× | −87.97% |
| 1,348-rule matrix | both | 2.75× | 2.79× | −59.62% |

[CPU 9](extend.json) · [CPU 5](extend-confirm.json) · [Work counters](extend-counts.json) · [Input generators](../../tools/extend_cases.py)

For 4,096 independent rules, 16,777,216 possible batch visits became 4,096 applications. The original engine already skipped applications after checking targets. The new index avoids most of those checks. It still allocates and visits bitset words. On the chains, most cost remains in transitive derivation. The repeated input hit 511 of 512 probes and the matrix hit 754 of 832. Bootstrap hit only 17 of 508 and Bulma 6 of 400. Sharing alone increased instructions slightly on the stress case. On Bulma, sharing also reduced 31 foreign store requests to two builds.

## Follow-up · Look up a contiguous registry range

A local rule created after every registration goes through the entire store in one call. Scheduling batches cannot accelerate that path. For one class selector, the [follow-up](../../extend/direct.rs) lazily indexes exact targets and borrows the corresponding slice of the original registry. This preserves order, derived entries and shared matching flags. Disjoint ranges, selector-bearing pseudos in extenders, extender line breaks and more complicated input selectors retain the full registry. The original check for whether every registration precedes a rule still scans registration indices.

The [second executable](../../tools/extend_direct.py) adds `direct` on top of `both`. Each generated rule has its own target, so **none of these lookups benefit from repeated selector results**.

| Registrations before rules | Reference → direct, CPU 9 | CPU 9 | CPU 5 | Instructions |
|---|---:|---:|---:|---:|
| 64, both → direct | 0.739 → 0.265 ms | 2.79× | 2.72× | −39.40% |
| 256, both → direct | 8.91 → 1.07 ms | 8.34× | 7.32× | −72.18% |
| 512, both → direct | 37.23 → 2.26 ms | 16.50× | 14.31× | −83.82% |
| 1,024, both → direct | 141.65 → 4.64 ms | 30.55× | 28.01× | −90.92% |
| 512, base → direct | 36.86 → 2.26 ms | 16.30× | 11.02× | −84.25% |
| 1,024, base → direct | 172.19 → 8.89 ms | 19.36× | 30.10× | −91.17% |

[CPU 9](extend-direct.json) · [CPU 5](extend-direct-confirm.json) · [Direct lookups by input and style](extend-direct-counts.json)

The last two rows use separate ABBA runs, so their timing ratios do not compose. Bootstrap, Bulma, the extension stress entry and rules-first control all recorded zero direct lookups and unchanged instruction counts to two decimal places. This makes the optimization useful for a specific registration pattern. The timing variance on those controls also shows why small wall-clock changes alone are weak evidence.

## Fresh processes and peak memory

Six processes per mode and entry include program startup, file reads, one compile, writing to the null device and shutdown. Three additional processes per mode measure Linux peak RSS while blocked writing verified CSS to a pipe. The table compares median elapsed times against **separate binaries** for experiment 15 and unmodified sasso. Peak RSS compares experiment 15 with the candidate on CPU 9.

| Input | Mode | vs experiment 15, CPUs 9 / 5 | vs stock, CPUs 9 / 5 | Peak MiB |
|---|---|---:|---:|---:|
| Bootstrap | both | 1.11× / 1.25× | 1.98× / 1.82× | 28.3 → 25.8 |
| Bulma | both | 1.04× / 0.98× | 2.56× / 2.24× | 57.1 → 54.3 |
| Font Awesome | both | 1.06× / 1.07× | 1.08× / 1.02× | 11.5 → 11.6 |
| 4,096 rules first | both | 3.97× / 3.02× | 3.17× / 2.89× | 77.7 → 77.1 |
| Repeated | both | 4.47× / 6.42× | 3.41× / 5.83× | 16.9 → 6.0 |
| Matrix | both | 2.50× / 3.54× | 2.70× / 3.23× | 21.5 → 9.8 |
| 512 registrations first | direct | 7.77× / 8.04× | 7.79× / 7.62× | 22.5 → 13.4 |
| 1,024 registrations first | direct | 16.90× / 14.99× | 16.12× / 15.10× | 58.1 → 21.9 |

[Processes on CPU 9](extend-process-9.json) · [CPU 5](extend-process-5.json) · [Follow-up on CPU 9](extend-direct-process-9.json) · [CPU 5](extend-direct-process-5.json)

Independent instruction controls on [CPU 9](extend-control-9.json) and [CPU 5](extend-control-5.json) put `both` at 4.80% below the experiment 15 binary for Bootstrap and 2.58% below for Bulma. Across all experiments the corresponding savings against stock are 53.72% and 65.72%. The incremental Bulma timing gain was inconsistent. The direct lookup has no demonstrated benefit for either framework.

## Correctness and scope

- [Seven modes](../../tools/extend_bench.py) checked 38 entries in expanded and compressed styles, including the [module and formatting cases](../../extend/guards.scss). CSS and diagnostics matched unmodified sasso. CSS was also compared with Dart Sass 1.104.1 on 2026-12-19, retaining the [two known adjustments](../output/README.md) for Bootstrap's compressed banner indentation and an empty dynamic custom property in the previous guard fixture.
- [Three more inputs](../../tools/extend_boundary.py) check newly scheduled batches 63, 64 and 128, the 1,024-key admission cap and 16 versus 17 selectors. The [follow-up driver](../../tools/extend_late.py) checked 48 inputs including those three, three more sizes and four registry cases in base, both and direct modes. All added inputs matched Dart Sass without adjustments.
- The [sass-spec differential](../../tools/extend_spec.py) selected 389 UTF-8 SCSS cases containing literal `@extend` in the entry or a sibling file from [the pinned suite](https://github.com/sass/sass-spec/tree/b39c3276821a6dc3dd4a0f7e1f63c48cb15e269b). All eight modes agreed on the library result and stderr in both styles, with [364 successes and 25 errors per style](extend-spec.json). This measures changes against base using default library options. It does not score upstream expectations or exercise every CLI option.
- Compiler unit tests passed 228 cases with one ignored. Source maps and the full conformance suite remain untested here. No changes were applied to the sasso checkout.

## Reproduce

Measured 2026-12-19 on a shared AMD Ryzen AI MAX+ 395. Use x86-64 Linux, GNU Make 4.3+, GNU patch, Python 3.12+, Node, npm, Rust 1.100.1 and a sibling checkout containing [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a) or set `SASSO_DIR`. The spec target fetches the pinned suite under `build/`. Adjust CPU IDs as needed. Run perf jobs serially because they share a counter file. Omit `RUNTIME_PERF=1` if hardware counters are unavailable.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j3 extend build/extend-profile build/extend-direct build/extend-spec
make profile-extend BENCH_ARGS="--cpu 9 --rounds 5"
make test-extend-units test-extend test-extend-spec
for target in bench-extend process-extend bench-extend-direct process-extend-direct; do
  RUNTIME_PERF=1 make "$target" BENCH_ARGS="--cpu 9 --rounds 3"
  EXTEND_CONFIRM=1 RUNTIME_PERF=1 make "$target" BENCH_ARGS="--cpu 5 --rounds 3"
done
```
