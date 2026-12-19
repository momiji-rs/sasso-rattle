# Experiment 22 · When does repeating an expression pay off?

**The combined one-entry caches reduced full-compile user instructions by 0.83% on Bootstrap and 1.34% on Bulma** against the independent experiment 20 build. A repeated color conversion in isolation sped up 2.58–2.87×, but changing the color each iteration made the same optimization slower. Extending a map cache to eight keys delivered thousands of additional hits on Bulma with little additional benefit.

## Full compile measurements

Each cell gives the elapsed speedup on CPU 9 then CPU 5. A value above 1 favors the candidate. The instruction deltas agreed to the precision shown. Every run parses SCSS from source, evaluates it and emits expanded CSS. Timings are medians of six in-process samples per side in three ABBA rounds. The second run reversed case and switch order. A separate Linux perf run subtracts a shorter batch from a longer one to estimate user instructions per compile.

| Input | Combined vs experiment 20 | Instructions | Combined vs same binary disabled | Instructions |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap 5.3.8 | 1.17 / 1.09 | −0.83% | 1.00 / 1.00 | −0.86% |
| Bulma 1.0.4 | 1.10 / 1.04 | −1.34% | 1.06 / 1.07 | −1.47% |
| Font Awesome 6.7.2 | 0.91 / 0.96 | ~0% | 0.96 / 1.06 | ~0% |
| Generated large stylesheet | 1.00 / 0.87 | +0.01% | 1.02 / 1.05 | ~0% |

Only `vs_directory` in the raw data compares `all` with the independent `directory-run expand` executable. Every other row compares a switch with `base` in the new executable. Timing varied even on inputs that never hit a cache. For Bootstrap, switching on all three caches in the same executable produced no measurable wall-time gain to two decimals. The larger timing differences across executables cannot be attributed solely to the cache.

### Which operations paid for their checks?

The following changes are relative to the same binary with new caches disabled. The controlled map has 31 entries, just below the previous fixed-key threshold. A lookup near the end normally scans almost the entire map.

| Workload | Mode | Speedup, CPU 9 / 5 | Instructions |
| --- | --- | ---: | ---: |
| Bootstrap | small | 1.09 / 1.21 | −0.86% |
| Bulma | dynamic | 1.04 / 1.06 | −1.37% |
| Bulma | recent | 1.02 / 1.05 | −1.43% |
| Bulma | channel | 1.00 / 1.00 | −0.13% |
| Fixed last key | small | 2.44 / 2.28 | −54.36% |
| Variable last key | dynamic | 2.01 / 2.21 | −48.99% |
| Variable first key | dynamic | 1.04 / 1.22 | −3.59% |
| Missing key | dynamic | 1.75 / 1.81 | −44.10% |
| Two alternating keys | dynamic | 1.03 / 0.86 | +1.71% |
| Two alternating keys | recent | 1.49 / 1.62 | −33.87% |
| Eight rotating keys | recent | 1.48 / 1.46 | −26.68% |
| Nine rotating keys | recent | 0.91 / 0.87 | +7.40% |
| Same color converted to OKLCH | channel | 2.87 / 2.58 | −54.08% |
| Changing color converted to OKLCH | channel | 0.95 / 0.96 | +1.13% |

**Decision.** Keep the one-entry variants available for workloads dominated by repeated scans. With Bulma the extra seven slots saved only 0.06 percentage points of instructions. The nine-key stress case shows the cost of continually evicting entries. The results give little reason to expand caching across arbitrary expressions or expect a 10× framework speedup. A more promising next test would measure how much time is spent resolving repeated module-qualified calls and preparing their arguments before any cache can help.

## Where inputs repeat

[Experiment 21](../audit/README.md) found that expression evaluation still occupied about 32% of Bootstrap and 27% of Bulma. [Experiment 18](../partial/README.md) already tried dependency checks for whole expressions inside loops. Here we profile visits across the entire compile, including function and mixin bodies, and try caches only at selected builtin calls.

The [observer](../../reuse/profile.rs) starts from the unmodified [experiment 20](../bindings/README.md) evaluator. It identifies a syntactic site by a heap address and a label within one evaluator. The function label uses the written member name. Each visit to a tracked site inspects the lexical operands before evaluation. “Same” matches the latest recognized snapshot and “Recent” matches one of the preceding seven distinct snapshots. These columns are disjoint.

| Expanded input | Expression | Visits | Sites | Recognized | Same | Recent |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Bootstrap | Variable | 89,287 | 3,916 | 88,960 | 42,637 | 10,175 |
| Bootstrap | Binary | 59,889 | 356 | 47,037 | 10,330 | 2,228 |
| Bootstrap | `map-get` | 11,807 | 21 | 11,807 | 7,465 | 93 |
| Bootstrap | `map-has-key` | 4,138 | 4 | 4,138 | 3,270 | 0 |
| Bulma | Variable | 97,001 | 1,364 | 96,980 | 33,363 | 19,981 |
| Bulma | Binary | 57,302 | 111 | 24,578 | 6,200 | 5,187 |
| Bulma | `channel` | 19,858 | 22 | 19,858 | 9,135 | 62 |
| Bulma | `has-key` | 9,261 | 1 | 9,261 | 8,739 | 0 |
| Bulma | `get` | 4,209 | 10 | 4,207 | 750 | 2,614 |
| Bulma | `getVar` | 11,854 | 1,521 | 9,313 | 5,730 | 98 |

The observer recognizes simple literals, lexical variables, arithmetic and selected wrappers, stopping at nested calls, complex templates, missing bindings, depth 12 or a limit of eight variable occurrences. It uses [experiment 18's representation checks](../../partial/plan.rs) after removing a bare slash from variable values. It compares numeric bits and simple units, quoted string contents and immutable backing allocations for supported collections and colors. Unknown visits leave the history untouched. Identical lexical operands can still refer to a different function, read mutable state, issue warnings or enter a different branch. Even a perfect count of repeated inputs would tell us little about how expensive each operation is.

## What can safely be reused?

The [driver](../../tools/reuse_source.py) modifies a generated copy of [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). It retains the previous builtin resolution, namespace, source map and syntax checks. Every lookup re-reads the current lexical operands. The [cache](../../reuse/last.rs) lives on the existing builtin recipe for that AST site, so it disappears with the stylesheet. The observer is a separate executable.

| Mode | Behavior |
| --- | --- |
| `base` | Keep experiment 20's existing fixed-key cache for maps with at least 32 entries. |
| `small` | Extend that cache to smaller maps. Keep the last map and result, requiring identical entry storage. |
| `dynamic` | Remember one variable string key and its position, including absence. A weak reference guards the map's backing allocation. Compare string contents as Sass map keys do, including equal quoted and unquoted keys. |
| `recent` | Replace the single dynamic key with eight positions in most-recently-used order. A different map clears the list. |
| `channel` | Remember the numeric result for a fixed channel and color space. Require the same live color allocation. |
| `all` | Combine `small`, `dynamic` and `channel`. |

The variable-key variants keep an optional index so a present key with a null value remains distinguishable from a missing key. Non-string variable keys still use the previous lookup path, including Sass unit conversion. Caches that retain references or add weak references can affect copy-on-write behavior. The ordinary benchmarks include this cost.

## Observed cache hits

Each denominator counts calls that reached the corresponding specialization. The earlier lexical observer also saw calls that bypassed these paths.

| Framework | Operation | One entry | Eight entries |
| --- | --- | ---: | ---: |
| Bootstrap | Fixed `map-get` | 7,424 / 11,641 | — |
| Bootstrap | Fixed `map-has-key` | 3,270 / 4,137 | — |
| Bootstrap | Variable `map-get` | 40 / 161 | 131 / 161 |
| Bulma | Variable `map.has-key` | 8,739 / 9,261 | 8,739 / 9,261 |
| Bulma | Variable `map.get` | 750 / 3,498 | 3,364 / 3,498 |
| Bulma | `color.channel` | 8,973 / 19,693 | — |

With eight entries, Bulma's variable `map.get` recovered all 2,614 additional repeats predicted by the observer. That raises the hit rate from 21.4% to 96.2%. The much more frequent `map.has-key` gained no hits. Font Awesome and the generated large stylesheet did not exercise any new shortcut.

The [controlled inputs](../../tools/reuse_bench.py) run 4,096 iterations. A repeating fixed key, a repeating variable string, a missing string key and an unchanged color each hit 4,095 times. Alternating two keys missed every time with one entry and hit 4,094 times with eight. Rotating through eight keys produced 4,088 hits. Adding a ninth key evicted the next key on every iteration, producing zero hits. Recomputing a color on every iteration also produced zero hits.

## Correctness and scope

- All six modes matched the independent experiment 20 executable on 84 inputs in expanded and compressed CSS, including diagnostics. [New guards](../../reuse/guards.scss) cover reassignment, present null values, missing keys, quoted and unquoted strings, equivalent numeric units, changing colors and shadowing. Stock CSS was compared with Dart Sass 1.104.1 using the existing [two adjustments](../../tools/storage_bench.py) for Bootstrap's compressed banner and an empty custom property in `output_guards`.
- On [13,841 pinned SCSS entries](reuse-spec.json), the final six modes matched experiment 20 in both styles on CSS, success or error, error details and stderr. Each style had 10,724 successes and 3,117 errors. This differential checks for regressions against the earlier Rust driver. It inherits prior differences from Dart Sass, including [deep nesting cases](reuse-overflow.json). An earlier build before introducing the eight-entry variant moved stack overflow locations on four such cases. These positions can depend on compiled frame sizes.
- The unit driver passed 234 tests with one ignored. The experiment changes no production sasso files and makes no new Rust vs Rattle comparison.

## Reproduce

Measurements taken 2026-12-19 on a shared AMD Ryzen AI MAX+ 395, Linux x86-64, Rust 1.100.1. Review the published captures from the repository root with `python3 tools/reuse_report.py`. To regenerate them, use GNU Make 4.3+, patch, Python 3.12+, Node, npm, Linux perf with user instruction counters and a sibling sasso checkout containing the pinned commit, or set `SASSO_DIR`. The spec harness fetches the pinned suite under `build/`. Pick two permitted CPU IDs. Run the two benchmarks serially.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j3 build/reuse-run build/reuse-profile build/reuse-spec
make test-reuse-units test-reuse-spec test-reuse
RUNTIME_PERF=1 make bench-reuse BENCH_ARGS="--cpu 9 --rounds 3"
REUSE_CONFIRM=1 RUNTIME_PERF=1 make bench-reuse BENCH_ARGS="--cpu 5 --rounds 3"
python3 tools/reuse_report.py build
```

[Visit and hit counts](reuse-counts.json) · [CPU 9 timings and instructions](reuse.json) · [CPU 5 timings and instructions](reuse-confirm.json)
