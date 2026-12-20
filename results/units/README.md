# Experiment 55 · Where does division spend its time?

**Keep the unit-aware loop as a candidate. Leave both caches off by default.** On Bootstrap the loop saved 8.70% of user instructions in long batches. Adding two caches raised this to 8.89%. On 10,000 distinct numeric calls the caches added 4.59% to instruction count. Neither framework reached 10× over stock sasso.

[Download the interactive report](units.html) and open it locally. Select a workload, batch, CPU and baseline. The reference for this experiment is [Joined from experiment 52](../chains/README.md). Experiments 53 and 54 remain separate.

## A small number of expensive calls

The 894 comparisons in [experiment 54](../branch/README.md) saw only some uses of `divide()`. A [separate trace](../../units/trace.rs) records the definition file, dispatch route, operand bits and units. All four builds saw the same 1,766 calls in Bootstrap.

| Definition | Direct argument reads | After evaluating arguments | General path |
| --- | ---: | ---: | ---: |
| `_rfs.scss` | 1,346 | 355 | 58 |
| `_functions.scss` | 5 | 1 | 1 |

Joined already runs 1,707 calls as whole numeric functions. Of the 58 remaining RFS calls, 56 divided rem by rem, one divided px by px and one divided rem by a bare number. The Sass implementation repeatedly subtracts the divisor and computes decimal digits. A single floating-point division would bypass its precision and rounding decisions.

[Loops](../../tools/units_source.py) runs the original loop operations through the existing register program and Rattle kernels. A [unit check](../../units/flow.rs) validates bindings on every call. Dimensional inputs must share one exact simple unit. Addition and subtraction require matching tags. Multiplication permits one dimensional operand at most. Every store preserves its destination tag, including branches and loop back edges. Comparisons can use bare numbers. Only a completed program writes magnitudes back to the current frame. Unsupported units, changed bindings and exhausted instruction budgets fall back to the evaluator. The surrounding function retains its original control flow and return units. Only the observer filters by function name.

| Bootstrap per compilation | Joined | Loops | Reuse | Both |
| --- | ---: | ---: | ---: | ---: |
| Calls to `eval_expr` | 156,554 | 113,329 | 113,329 | 113,329 |
| Native loop executions | 1 | 58 | 15 | 15 |
| Loop results replayed | 0 | 0 | 43 | 43 |
| Whole `divide()` results reused | 0 | 0 | 0 | 1,456 |

**Reuse** stores up to 32 successful snapshots per loop program. The key includes the exact bits of each numeric binding. After validation the arithmetic is independent of the common unit, so a replay retains the current units. **Both** adds a [per-closure table](../../units/cache.rs) for up to 256 successful numeric results with at most three arguments. It uses the exact bits after filling defaults and runs after the existing eligibility checks. Neither cache survives compilation. The [raw counts](units-counts.json) include both styles.

## Timings

Paired median speedups against Joined, with CPU 9 and CPU 5 in that order. Above 1× means lower cost. The table uses [long batches](units-long.json) and their [second run](units-long-confirm.json).

| Workload | Build | Instructions saved | User cycles | Elapsed time |
| --- | --- | ---: | ---: | ---: |
| Bootstrap | Loops | 8.698% | 1.043× / 1.062× | 1.026× / 1.004× |
| Bootstrap | Reuse | 8.721% | 1.066× / 1.049× | 1.082× / 1.097× |
| Bootstrap | Both | 8.893% | 1.042× / 1.043× | 1.069× / 1.071× |
| Bulma | Loops | 0.000% | 1.002× / 0.989× | 1.057× / 1.065× |
| Bulma | Both | −0.036% | 0.983× / 0.997× | 0.946× / 1.125× |
| [96 Bootstrap divisions](../../units/decimal.scss) | Loops | 83.244% | 4.716× / 4.456× | 4.764× / 4.082× |
| [512 identical calls](../../units/repeated_kernel.scss) | Both | 64.106% | 3.655× / 3.646× | 4.288× / 4.864× |

Bootstrap Loops won 7 of 8 cycle comparisons on each CPU and 5 and 4 of 8 elapsed comparisons. The [short run](units-time.json) and [confirmation](units-time-confirm.json) gave 1.177× and 0.865× elapsed against Joined, or 2.406× and 2.632× against stock sasso 0.23.3. The instruction reduction is much more repeatable than the wall time. The synthetic cases concentrate repeated work. Bulma has no qualifying dimensional loops and saved little from reusing 174 of 537 `powerNumber()` calls.

Each CPU and batch length uses eight paired passes with alternating driver order. CPU 5 reverses workload order and starting order. Short and long batches compile each framework 3 and 12 times, the division fixture 2 and 6 times and the repeated function 10 and 30 times. Elapsed time covers warm parsing, imports, evaluation and emission. Perf user counters include startup and one warmup. Observers run separately.

## Where could larger savings come from?

An [observer](../../units/colors.rs) on Loops grouped interpreted calls by closure and exact positional color arguments, including spelling and color space. It counts visits to `eval_expr` inside each body. Nested calls overlap, so these rows cannot be added. The [capture](units-colors.json) agrees across styles.

| Function | Distinct inputs | Repeat calls | Visits in repeat calls |
| --- | ---: | ---: | ---: |
| Bootstrap `luminance` | 58 | 240 | 14,640 |
| Bootstrap `contrast-ratio` | 93 | 56 | 7,952 |
| Bootstrap `opaque` | 101 | 56 | 504 |
| Bulma `bulmaColorBrightness` | 2 | 53 | 2,544 |
| Bulma `bulmaColorLuminance` | 221 | 0 | 0 |

Repeated Bootstrap `luminance()` bodies account for 12.9% of the remaining expression visits. Their time share is unknown. The next test should establish whether a closure can safely reuse an entire result when its captured list, helper bindings and diagnostic behavior stay unchanged. Include a mutation of `$_luminance-list`, a replacement helper and repeated warnings. Compare the cost of those checks with recomputation on Bulma's distinct inputs. This experiment only counts repeated colors.

## Correctness and limits

* All three candidates passed 262 Rust tests each with one ignored. On 208 inputs in both styles all four builds matched stock sasso CSS and stderr. CSS comparisons with Dart Sass 1.104.1 retain the existing adjustments for Bootstrap's compressed banner and an empty custom property. Six [source map fixtures](units-maps.json) matched CSS and VLQ mappings. A late missing-target error also matched.
* The [generated matrix](../../tools/units_matrix.py) exercises 144 calls to Bootstrap's actual division function across amounts, divisors, units and precision. All 144 passed the unit check and 96 replayed. [Additional checks](units-matrix.json) cover cache capacity, defaults, cross-unit reuse, mixed units, changing tags and fallback after exhausting the instruction budget.
* For each style the pinned suite contains 13,841 UTF-8 SCSS inputs, with 10,724 successes and 3,117 errors in Joined. [Timed builds](units-timed-spec.json) matched Joined throughout. [Ordinary builds](units-spec.json) had 24 diagnostic differences across three candidates and two styles. All four affected cases already produce `Stack Overflow` in Joined and differ from [Dart Sass 1.104.1](units-overflow.json). The reported column on line 1 moved earlier. The harness allows these four cases and records their positions.

| libsass-todo-issues | Joined | Loops | Reuse and Both |
| --- | ---: | ---: | ---: |
| issue_221260 | 725 | 676 | 685 |
| issue_221262 | 553 | 530 | 530 |
| issue_221264 | 752 | 703 | 712 |
| issue_221292 | 552 | 529 | 529 |

## Reproduce

Run `python3 tools/units_report.py` to validate the captures and replay the offline report. Fresh runs require GNU Make 4.3+, patch, Python 3.12+, Rust 1.100.1, Node, npm, Linux perf with user counters and a sibling sasso checkout containing the pinned commit or `SASSO_DIR`. Run benchmarks serially on two available CPUs.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j8 test-units test-units-rust test-units-maps test-units-matrix test-units-colors
make test-units-spec
make test-units-timed-spec
make bench-units BENCH_ARGS="--cpu 9 --rounds 4"
UNITS_CONFIRM=1 make bench-units BENCH_ARGS="--cpu 5 --rounds 4"
UNITS_LONG=1 make bench-units BENCH_ARGS="--cpu 9 --rounds 4"
UNITS_LONG=1 UNITS_CONFIRM=1 make bench-units BENCH_ARGS="--cpu 5 --rounds 4"
python3 tools/units_report.py build --write
```
