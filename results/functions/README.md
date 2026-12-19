# Experiment 14 · Native SassScript functions

**Bootstrap retired 8.17% fewer user instructions over a complete compile with native loops already enabled.** Compiling the function around the loop accounted for 8.10 percentage points of that reduction. Direct reads of simple arguments added about 0.06 points. The most useful change for this workload was to remove the call frame and the surrounding interpreted statements together.

The results give little support for a general 10× speedup. In particular, the earlier color cache removed most of the work this optimization could reach in Bulma. A better target there is the remaining work in mixins and CSS construction.

## The comparison

One Rust executable compiles each entry from scratch in three modes. All modes use the native loops from [experiment 13](../aot/README.md), compact values, template plans, the bounded color cache and the scoped allocator. The two new modes share the same eight precompiled functions.

| Mode | How a call runs |
|---|---|
| `base` | Use the existing evaluator, with native code for eligible loops. |
| `call` | Evaluate arguments normally. After the template and result caches miss, execute a matching native function with its own registers. |
| `leaf` | Also try a direct path for simple numeric literals and variables before collecting positional arguments. Complex arguments still use the caller's evaluator. |

The [function analyzer](../../functions/specialize.rs) checks a closure once per compilation. It assigns numeric slots to parameters, literals and locals, resolves supported built-ins and records operations and control flow. The [generator](../../tools/function_generate.py) consumes only integer instructions and register indices. Each native match compares the complete instruction sequence and register count. Values, names and source positions stay in the compiler. New constants and default values can share a program without reusing a result.

The language includes unitless arithmetic, conditional returns, nested loops, ascending integer `@for` loops from one, `math.div` and selected RGB channel reads. For unitless numbers the compiler can prove that two `unit()` results agree. It can then omit a branch guarded by their inequality and skip a dead map of unique literal string keys and numeric values. Global built-ins must still be unshadowed. A required deprecation probe must already exist in the evaluator's own memo. The analyzer never records a warning on the evaluator's behalf.

The generated code has no externally visible writes. Units, unsupported signatures, unknown programs, errors and a shared 10,000-iteration limit send execution back to the existing evaluator. The early argument path can retry a failed numeric computation at the later call hook. Effectful arguments are evaluated only by the ordinary caller. Source maps, host functions and certain CSS contexts disable specialization. There is no general compilation of arbitrary user calls, recursion or closures over mutable variables.

## Complete compilation in a running process

Each cell gives baseline median time divided by candidate median time on CPU 9 / CPU 5. Instruction changes compare each mode with its own base. Values above 1× mean less time. The timer includes imports, parsing, evaluation, emission and result disposal. It excludes process startup, entry-file reading and one priming compile.

| Input | Call speedup | Leaf speedup | Call instructions | Leaf instructions |
|---|---:|---:|---:|---:|
| Bootstrap 5.3.8 | 0.91× / 1.07× | **1.11× / 1.18×** | −8.10% | −8.17% |
| Bulma 1.0.4 | 1.05× / 1.04× | 1.03× / 0.98× | −0.55% | −0.51% |
| Font Awesome 6.7.2 | 0.98× / 1.00× | 0.98× / 1.03× | +0.02% | +0.03% |
| Series, 128 outer iterations | 1.21× / 1.45× | 1.22× / 1.33× | −18.06% | −17.06% |
| Series, 640 outer iterations | 1.32× / 1.21× | 1.24× / 1.28× | −16.50% | −16.08% |
| 16 repeated colors | 0.91× / 1.03× | 1.11× / 1.00× | −1.31% | −1.18% |
| 1,024 unique colors | **1.69× / 1.82×** | 1.71× / 1.53× | −45.77% | −45.70% |
| 10,000 scalar calls | 2.32× / 2.73× | **2.48× / 2.77×** | −56.67% | −59.94% |

[Run A](function.json) and [run B](function-confirm.json) use six samples per side in ABBA order, reversing the candidate order on CPU 5. The raw `stock_us` field denotes `base`. The host was shared. In run A the two Bootstrap baseline medians alone varied from 38.55 to 47.53 ms. The timings cannot establish whether an extra argument shortcut helps Bootstrap. The stable instruction counts favor the simpler `call` path for further work unless tiny numeric helpers dominate.

A [separate control](function-control.json) compared the previous executable directly on CPU 9. The disabled hook changed instructions by at most 0.13% across the eight inputs. Bootstrap went from 377.58 million instructions in the previous executable to 346.96 million with `call` and 346.71 million with `leaf`. The [control script](../../tools/function_control.py) checks CSS and stderr before differencing two perf runs to remove startup and priming.

## One compilation per process

The [CPU 9](function-process-9.json) and [CPU 5](function-process-5.json) samples include launch, entry I/O, output to a null sink and exit. Each mode ran six times in alternating order with warm filesystem caches. Raw times are in microseconds.

| Input | Call speedup | Leaf speedup |
|---|---:|---:|
| Bootstrap | 1.08× / 1.07× | 1.09× / 1.04× |
| Bulma | 1.04× / 0.98× | 1.06× / 0.93× |
| Font Awesome | 0.94× / 0.79× | 1.17× / 0.87× |
| 1,024 unique colors | 1.29× / 1.54× | 1.34× / 1.44× |
| 10,000 scalar calls | 1.73× / 1.94× | 1.86× / 2.17× |

## Coverage and cost

The [counters](function-counts.json) are collected separately from timings. In `base`, body counts exclude calls already served by template plans or the color cache. In `leaf`, they also exclude successful early reads.

- Bootstrap reached 1,766 calls to `divide`. Of these 1,707 ran natively, including 1,351 with direct argument reads in `leaf`. The other 59 used normal evaluation.
- Bulma reached just 537 calls to `powerNumber` after the earlier optimizations. All 537 specialized. Font Awesome had no successful specialization.
- The repeated palette reached only 16 calls to `weighted`. Changing to 1,024 unique colors made every call reach the native function.
- The [scalar case](../../functions/scalar.scss) computes a multiply and addition with a local and two default arguments. Its outer loop and accumulation remain interpreted.

[Five builds](function-cost.json) measured median costs of 248.96 ms to collect programs from seven training inputs, 0.84 ms to generate and write Rust and 113.06 ms to build the 16,790-byte archive. The median combined duration was 365.50 ms. These costs assume a built collector and exclude building and linking the compiler driver. Training uses both Bootstrap and Bulma. The [generated Rust](functions.rs) is linked statically before measurement. A new program set requires rebuilding the executable. This prototype targets repeated use of a fixed set of functions.

## Correctness and reproduction

All three modes matched pinned sasso CSS and stderr in both styles for 27 inputs. The CSS oracle was Dart Sass 1.104.1 with the previously documented four-line indentation adjustment for the compressed Bootstrap banner. The [held-out fixture](../../functions/guards.scss) checks changed literals, keyword and unit fallbacks, modified operators, captures, side effects, shadowed built-ins and a loop bailout. A [separate matrix](function-matrix.json) of 145 calls matched the oracle without adjustments in both styles. It includes actual Bootstrap and Bulma functions with signed inputs and different precisions, and a loop at 9,999, 10,000 and 10,001 iterations. The compiler suite passed 228 tests with one ignored. This is a targeted differential check. The full sass-spec suite was outside this experiment.

Measured 2026-12-19 on a shared AMD Ryzen AI MAX+ 395. Use x86-64 Linux, GNU Make 4.3+, GNU patch, Python 3.12+, Node, npm, Rust 1.100.1 and a sibling checkout containing [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a) or set `SASSO_DIR`. Adjust CPU IDs as needed. Without perf permissions omit `RUNTIME_PERF=1` and skip the final control.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j3 functions build/aot-run
make test-functions test-functions-units
python3 tools/function_matrix.py
RUNTIME_PERF=1 make bench-functions BENCH_ARGS="--cpu 9 --rounds 3"
FUNCTION_CONFIRM=1 RUNTIME_PERF=1 make bench-functions BENCH_ARGS="--cpu 5 --rounds 3"
python3 tools/function_control.py --cpu 9
```

The generated programs include operations derived from [Bootstrap](LICENSE-bootstrap) and [Bulma](LICENSE-bulma), both MIT licensed.
