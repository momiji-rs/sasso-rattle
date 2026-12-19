# Experiment 04 · SassScript evaluation and SCSS compilation

[Run A](2026-12-19-a.json) · [Run B](2026-12-19-b.json) · [Dart Sass 1.104.1 digests](dart-sass-1.104.1.json) · [繁體中文摘要](../../README.zh-TW.md)

**Keep the Rust compiler as the baseline.** On two runs, Rattle took less time on seven of eleven files when compiling against stock Rust with its default allocator. With sasso’s CLI allocator enabled in Rust, four files were faster in both runs, including a near tie on arithmetic. The strongest repeatable gains were on variable scope, large map literals and heavy selector extension. User functions and selector lists favored Rust with the arena.

## Results

Each cell gives the change in median time for Rattle relative to the named Rust build, in **run A / run B** order. Negative values mean less elapsed time. The last column uses the allocator installed by the sasso CLI.

| Workload | Evaluate vs stock Rust | Evaluate vs port built with rustc | Compile vs stock Rust | Compile vs Rust with arena |
|---|---:|---:|---:|---:|
| `arithmetic` | +2.8% / -5.5% | +5.2% / +0.8% | +5.2% / +12.4% | -1.1% / -0.8% |
| `map_lookup` | +2.5% / +1.0% | +5.9% / +0.5% | +2.1% / +4.5% | +9.0% / -1.2% |
| `scope` | -17.7% / -18.1% | -12.9% / -17.8% | -19.0% / -15.5% | -19.9% / -19.0% |
| `large` | +1.8% / -2.6% | +17.5% / +0.4% | -3.2% / -15.7% | -6.5% / +18.6% |
| `each_map` | +9.0% / +9.2% | +1.3% / -5.9% | +7.5% / +7.0% | +9.3% / +7.9% |
| `extend_heavy` | -32.5% / -32.3% | -33.0% / -36.0% | -31.3% / -31.3% | -8.2% / -7.2% |
| `large_map_literal` | +11.9% / +9.6% | +10.0% / +25.1% | -17.4% / -14.8% | -18.8% / -16.7% |
| `legacy_deprecations` | -5.3% / -9.5% | -7.1% / -3.0% | -5.3% / -8.8% | +2.3% / +2.6% |
| `module_calls` | -3.2% / +1.6% | -4.1% / -8.7% | -3.1% / -2.0% | +4.5% / +0.5% |
| `selector_lists` | -16.0% / -16.9% | -14.6% / -16.2% | -13.5% / -14.0% | +17.6% / +13.1% |
| `user_functions` | +16.5% / +13.2% | +10.7% / +10.9% | +11.2% / +10.6% | +21.8% / +13.3% |

The 2,048-entry map literal takes 10–12% longer to evaluate on Rattle yet 17–19% less time to compile against Rust with the arena. The [parser experiment](../parser/README.md) found a large parsing advantage on the same file. That result does not extend to map iteration. The `each_map` workload took 8–9% longer to compile here.

The `large` and `map_lookup` arena comparisons changed sign between runs. A [12-round repeat](2026-12-19-repeat.json) on those two inputs gave −0.4% for `large` and +0.5% for `map_lookup`. Absolute times also fluctuated substantially. Neither workload supports a reliable speed claim.

## What the timers include

[The driver](../../tools/eval_driver.rs) reads the SCSS once per process. The timer covers repeated operations in one thread. Expanded CSS is used for timing.

* **Evaluation** starts from a parsed, validated tree. One warm-up fills lazy call-site caches. Each iteration constructs a fresh evaluator, runs `eval_sheet` including extension resolution, then drops the evaluator and output nodes. Serialization happens outside the timer. The tree can retain call facts across evaluations, so this path runs without an arena reset.
* **Compilation** calls the library’s `compile` on an in-memory string and drops its result on each iteration. It includes parsing, declaration validation, evaluation, CSS emission and the owned result copy. The arena control uses the original sasso `ScopedAlloc` and its scope per compile. These times exclude CLI startup, disk I/O and source maps.

Each comparison uses four Rust–Rattle–Rattle–Rust rounds on logical CPU 14, with eight fresh process samples per toolchain per run. [The timing harness](../../tools/run.py) selects a common iteration count for each pair from a calibration pass. The driver checks CSS before and after the timed loop. The Rust controls are separate paired runs, so their Rattle samples can differ. The host was shared. Small changes and sign reversals need more evidence.

The [three focused workloads](../../evalbench/cases) check arithmetic with units and rounding, nested map reads and copy-on-write updates, and lexical scope with parameter shadowing and loop-carried writes. The other eight are [sasso benchmark files](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a/bench/corpus). All are self-contained. The module workload uses built-in Sass modules.

## How much of sasso ran

[The generator](../../tools/eval_source.py) takes a Git archive of sasso 0.23.3. The stock Rust controls append the driver to the original crate root so it can access private APIs. The port builds with both rustc and Rattle. Both Rust builds use `-O`, thin LTO, one codegen unit and abort on panic. Rattle uses O3 with its standard theorem and verdict checks enabled.

The port changes several representations and omits integration points that these workloads never use.

* Lists and calculation arguments use `Rc<Vec<T>>` so unique owners can still detach nested values during destruction. Map entries already use that representation.
* Callable and module references use their concrete types to avoid dynamic downcasts. Module comparisons use `Rc::ptr_eq`. The forwarding table holds shared module references instead of integer addresses. These changes can affect object lifetimes.
* The port uses its default allocator with inert arena hooks. No host functions are registered. Requests for opaque host handles fail explicitly. The port omits layout assertions, expands included tables and excludes two upstream tests that spawn external processes. Only the stock arena control installs the sasso allocator.

This experiment adds no functional proof of evaluator semantics. It checks successful CSS output for these inputs. It does not establish equivalence for diagnostics, filesystem imports, external callbacks or the entire Sass language.

## Correctness

The [live oracle](../../tools/eval_oracle.cjs) calls Dart Sass 1.104.1’s `compileString` for both expanded and compressed CSS. All 22 outputs matched stock Rust byte for byte, without newline normalization. Offline tests compare stock Rust against the saved SHA-256 digests. They also compare each output against six paths, giving 132 comparisons in total.

| Driver | Evaluate | Compile |
|---|---|---|
| Stock Rust | Checked | Reference |
| Stock Rust with arena | — | Checked |
| Port with rustc | Checked | Checked |
| Port with Rattle | Checked | Checked |

## Reproduce

Follow the [toolchain setup](../../README.md#reproduce-the-experiment). The offline check needs no Node installation. Choose an available CPU and save `build/eval.json` between runs.

```sh
make -j3 evaluator
python3 tools/eval_bench.py
make bench-eval BENCH_ARGS="--cpu 14 --rounds 4"
```

To repeat the two variable arena comparisons on the same CPU, run the following after the main check.

```sh
PYTHONPATH=tools python3 - <<'PYTHON'
from eval_bench import cases, benchmark
rows = (c for c in cases() if c[0] == "arena" and c[1] in ("large", "map_lookup"))
benchmark(14, 12, rows, "eval-repeat.json")
PYTHON
```

For a fresh comparison with Dart Sass, install the pinned package under the ignored build directory and run the live check.

```sh
npm install --prefix build/dart --ignore-scripts --no-audit --no-fund sass@1.104.1
make parity-eval
```
