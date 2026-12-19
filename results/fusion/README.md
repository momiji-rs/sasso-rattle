# Experiment 24 · How much does skipping expression visits save?

Combining a call with its parent operator eliminated **65,240 of 407,229** evaluator visits on Bulma. Full compilation used **2.89% fewer user instructions** and measured **1.04×** on both CPUs against [experiment 23](../early/README.md). Even a 16% reduction in visits leaves most of the work in place. These results give no evidence for a tenfold speedup on whole stylesheets.

## Full compiles

The table compares the previous executable (`early-run forward`) with all six shortcuts enabled (`fusion-run all`). Speedup is the old median divided by the new one. Instructions are per compile. Both runs agreed on the instruction changes at the precision shown.

| Input | Fusions | Evaluator visits before → after | CPU 9 ms | CPU 5 ms | Speedup 9 / 5 | Instructions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Bootstrap 5.3.8 | 14,368 | 245,530 → 219,810 | 19.322 → 18.822 | 19.295 → 19.536 | 1.03× / 0.99× | −1.26% |
| Bulma 1.0.4 | 32,620 | 407,229 → 341,989 | 36.764 → 35.295 | 32.103 → 30.917 | 1.04× / 1.04× | −2.89% |
| Font Awesome 6.7.2 | 348 | 23,820 → 23,124 | 3.470 → 3.451 | 3.301 → 3.182 | 1.01× / 1.04× | −0.18% |
| `large` | 0 | 38,812 → 38,812 | 6.590 → 7.008 | 5.915 → 6.043 | 0.94× / 0.98× | ≈0% |
| `outer_write` | 0 | 14,472 → 14,472 | 0.272 → 0.274 | 0.264 → 0.265 | 0.99× / 1.00× | +2.27% |

The two controls show why elapsed time alone is hard to interpret. `large` slowed down with virtually unchanged instruction counts. The loop in `outer_write` paid a measurable instruction cost even though it used none of the shortcuts. On Bootstrap, 10.48% fewer visits did not produce a consistent wall time win.

The [harness](../../tools/fusion_bench.py) also isolates each switch within the new executable. Compared with `fusion-run base`, `all` saved 2.98% of instructions on Bulma and 1.46% on Bootstrap. On Bulma, `channel` alone saved 1.25%, the largest single contribution. On Bootstrap, `pair` alone **added 0.12%** despite 4,137 matches. On `outer_write`, enabling the switches added 1.63%. This makes the cost of checking for a match a priority for the next experiment. A useful test would identify eligible sites once during parsing and compare the added parse and storage cost against repeated checks in the evaluator.

## Which expressions paid off?

The [profiler](../../fusion/profile.rs) observes each entry to `eval_expr_inner` in a separate build of experiment 23. It labels the immediate children, looking through one pair of parentheses and recording up to six argument shapes plus arity. Nested expressions overlap. Frequency measures visits, not time spent on a shape. Bulma compared two channel calls 9,261 times and tested `has-key` against `false` another 9,261 times. Bootstrap used three recurring forms of `if(map-has-key(...), map-get(...), ...)`, each 1,379 times.

A [second instrumented build](../../tools/fusion_visits.py) directly counts entries with fusion disabled and enabled. The disabled counts match the profile totals. The enabled counts of successful matches agree with the ordinary driver's audit mode. None of these counters were collected during timing.

Each focused input repeats one expression 4,096 times, emits the final value and goes from 12,302 visits to 4,110. The table compares each switch **alone** against `base` in the same executable, including parsing and output.

| Switch | Expression | CPU 9 / 5 speedup | Instructions |
| --- | --- | ---: | ---: |
| `leaf` | `$x == 96px` with `$x: 1in` | 1.39× / 1.38× | −18.28% |
| `type` | `meta.type-of($x) == "number"` | 1.94× / 1.89× | −37.61% |
| `predicate` | `m.has-key($data, $key) == false` | 1.07× / 1.08× | −9.12% |
| `channel` | Compare the HSL lightness of two colors | 1.87× / 1.85× | −27.53% |
| `product` | `$digit * 10 + m.get($data, $key)` | 1.16× / 1.16× | −14.07% |
| `pair` | `if(map-has-key($data, key), map-get($data, key), 0)` | 1.31× / 1.32× | −15.92% |

## Implementation and limits

The [generator](../../tools/fusion_source.py) edits a private copy of the experiment 23 Rust driver based on [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). The [operator checks](../../fusion/operators.rs) run after the existing numeric shortcut. They exclude source maps, plain CSS and supports declarations. Qualified calls require the expected builtin module. Global calls require no shadowing function, star imports or host functions. A failed guard returns to ordinary evaluation.

- `leaf` borrows a lexical variable for literal equality and delegates numbers to Sass equality. `type` compares the type name directly. `predicate` uses the existing map recipe. `tests` groups these three.
- `channel` requires matching spaces and channels. The [operand helpers](../../fusion/operands.rs) retain the original number conversion, including the percentage round trip. `product` accepts unitless operands and keeps multiplication and addition separate.
- `pair` checks the same variable and literal key in both calls. One lookup retains an optional index tied to the map entries by a weak reference. A present null selects the true arm. Only a missing key evaluates the fallback. The legacy calls still emit deprecations in order.

## Verification

- All nine modes matched experiment 23 for CSS and stderr on 99 successful inputs in both styles. The previous driver was checked against stock sasso. Stock CSS was compared with Dart Sass 1.104.1 using [two inherited adjustments](../../tools/storage_bench.py) for compressed Bootstrap banner indentation and the missing empty custom property in `output_guards`.
- [Guards](../../fusion/guards.scss), [shadowing](../../fusion/shadow.scss), [warnings](../../fusion/warnings.scss) and a [late failure](../../fusion/late-error.scss) exercise changing maps, null values, branch laziness, unit conversion and function resolution. [Unit checks](../../fusion/checks.rs) compare warning order and source maps against disabled fusion. The test driver passed 238 tests with one ignored.
- The [SCSS differential](../../tools/fusion_spec.py) covered 13,841 inputs in each style, with 10,724 successes and 3,117 errors per style in experiment 23. With the [benchmark flags](fusion-timed-spec.json), both endpoints of the new driver matched experiment 23 exactly.
- In the [ordinary optimized test build](fusion-spec.json), four deeply nested malformed inputs shifted the reported column of a parser stack overflow in **every** mode, including disabled fusion. That accounts for 72 records across nine modes and two styles. CSS, success status and stderr stayed identical. The parser source was unchanged. The generated stack reservation in `parse_bracketed_list` changed from 232 to 184 bytes, relevant because the guard measures stack bytes. These four inputs already differ from [Dart Sass 1.104.1](fusion-overflow.json). The differential measures changes against the previous driver and does not establish Dart Sass parity.

## Reproduce

Measured 2026-12-19 on a shared AMD Ryzen AI MAX+ 395 running x86-64 Linux with Rust 1.100.1. Both timed drivers use `-O -Ccodegen-units=1 -Cpanic=abort`. The entry file is read once per process. Every warmed in-process compile parses, evaluates, resolves imports and emits expanded CSS anew. Three calibrated ABBA rounds give six samples per side. The second run reverses workload and switch order. Linux perf counts `instructions:u` separately and subtracts a shorter batch to remove startup and warmup.

Run `python3 tools/fusion_report.py` to check the published captures. For a fresh run use GNU Make 4.3+, patch, Python 3.12+, Rust, Node, npm, Linux perf with user instruction counters and a sibling sasso checkout containing the pinned revision, or set `SASSO_DIR`. The harness fetches the pinned spec checkout. Choose available CPU IDs and run benchmarks serially.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j3 build/fusion-run build/fusion-profile build/fusion-spec
make test-fusion-units test-fusion-spec test-fusion-timed-spec test-fusion-visits
RUNTIME_PERF=1 make bench-fusion BENCH_ARGS="--cpu 9 --rounds 3"
FUSION_CONFIRM=1 RUNTIME_PERF=1 make bench-fusion BENCH_ARGS="--cpu 5 --rounds 3"
python3 tools/fusion_report.py build
```

[CPU 9](fusion.json) · [CPU 5](fusion-confirm.json) · [Expression shapes](fusion-shapes.json) · [Matches](fusion-counts.json) · [Visits](fusion-visits.json)
