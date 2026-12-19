# Experiment 26 · Borrowing numbers with the same unit

On Bootstrap, reading both operands once saved **3.72% of user instructions** relative to experiment 25. It removed 31,466 evaluator visits but measured 0.99× and 1.00× on elapsed time. Same-unit loops sped up. Other units and some unitless inputs slowed down. I would keep this in the experiment repository.

## Where does the series stand?

The [cumulative comparison](../../tools/dimensions_total.py) runs the `single` variant directly against [stock sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a) on the six inputs from [experiment 21](../audit/README.md). Each column gives stock divided by `single` on CPUs 9 and 5. These figures include earlier experimental optimizations. A value above one favors `single`.

| Expanded input | Wall speedup | User cycles ratio | User instructions ratio |
| --- | ---: | ---: | ---: |
| Bootstrap 5.3.8 | 2.08× / 2.03× | 2.15 / 2.13 | 2.75 / 2.75 |
| Bulma 1.0.4 | 3.78× / 2.87× | 3.79 / 3.12 | 3.91 / 3.91 |
| Font Awesome 6.7.2 | 1.03× / 1.06× | 1.06 / 1.06 | 1.03 / 1.03 |
| Large stylesheet | 1.00× / 1.01× | 1.02 / 1.01 | 1.08 / 1.08 |
| Heavy `@extend` | 0.90× / 1.05× | 0.92 / 1.06 | 1.10 / 1.10 |
| Outer writes | 7.92× / 10.26× | 7.86 / 10.46 | 14.92 / 14.92 |

Only one run of the outer-write loop crossed 10× by elapsed time. It recorded zero hits for this experiment's shortcut. No framework approached 10×. Heavy extension regressed in one run.

Measured on 2026-12-19 on a heavily loaded shared AMD Ryzen AI MAX+ 395 running x86-64 Linux. The stock, experiment 25 and `single` executables all use Rust 1.100.1 with `-O -Cpanic=abort -Ccodegen-units=1` and the scoped arena allocator. The driver reads the entry file once per process. Each warmed compile parses, evaluates, imports and emits expanded CSS afresh. For this table, six samples per side alternate the three executables in forward and reverse order. [Batch counters](../../tools/audit_time.py) include process overhead and the warmup, divided by the number of compiles including warmup. Wall time excludes both. The second CPU reverses case and starting order. The report also prints the experiment 25 ratios.

## What changed?

[Experiment 25](../dispatch/README.md) found that 15,731 of Bootstrap's 18,732 failed unitless checks compared or subtracted values with the same unit. The ordinary evaluator already skips conversion for identical units. After a failed check, however, it evaluates both operands again, clones their values and calls the general coercion routine.

The [new arithmetic path](../../dimensions/numbers.rs) borrows numbers from lexical frames. It accepts addition, subtraction and the four ordering comparisons when both numbers have a single identical unit. Comparisons return a boolean. Addition and subtraction retain the left operand's unit. The checks run on each visit because even one expression may see different types and units on successive calls. The two reads can borrow the same scope. Neither executes Sass code or calls host functions while the borrow is live.

The [generator](../../tools/dimensions_source.py) builds three variants from the previous direct dispatch driver.

| Variant | Handling of a numeric site |
| --- | --- |
| `retry` | Try the existing unitless operation first, then read the operands again for the same-unit test. |
| `single` | Read the left operand once to choose the unitless or same-unit path. A successful operation reads each operand once. |
| `wide` | Also classify dimensioned literals as candidates for these six operators, so `$a + 2px` can use the same path. |

Different units, complex units, slash values and non-numbers fall back to the general evaluator. The guard checks for compound units before comparing unit names because a compound unit can expose its first numerator as the unit name. Multiplication, modulo, plain CSS, supports declarations and source maps keep their previous paths.

## Work per Bootstrap compile

| Counter | Experiment 25 | Retry | Single | Wide |
| --- | ---: | ---: | ---: | ---: |
| Same-unit hits | 0 | 15,733 | 15,733 | 15,737 |
| Evaluator entries | 219,810 | 188,344 | 188,344 | 188,336 |
| Variable reads | 140,797 | 143,043 | 125,095 | 125,095 |
| Number value clones | 52,665 | 21,199 | 21,199 | 21,195 |
| Coercion calls | 19,197 | 3,464 | 3,464 | 3,460 |

The 15,733 hits in `single` include 8,177 greater-than-or-equal comparisons, 7,554 subtractions and two additions. [Separate observers](../../tools/dimensions_audit.py) count `eval_expr_inner`, `read_site`, explicit `Value::clone` calls on numbers and `coerce_pair`. A number clone may only increment a reference count. These counts do not measure allocations. Across all 16 observed inputs, each hit accounted for two fewer evaluator entries and one fewer coercion call. The count of successful unitless operations stayed constant.

## Full compiles against experiment 25

Each cell in the first three columns shows the change in user instructions. Negative values mean fewer instructions. The last column shows elapsed speedup on CPU 9 then CPU 5 for `single` only. The [full report script](../../tools/dimensions_report.py) reproduces both metrics for every variant.

| Input | Retry | Single | Wide | Single wall 9 / 5 |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap | −2.95% | −3.72% | −3.73% | 0.99× / 1.00× |
| Bulma | +0.06% | +0.10% | +0.09% | 1.02× / 0.98× |
| Font Awesome | +0.04% | +0.05% | +0.05% | 1.02× / 1.06× |
| Outer writes | +1.24% | +2.56% | +2.56% | 0.97× / 1.01× |
| `rem` comparison | −21.80% | −33.81% | −33.81% | 1.60× / 1.49× |
| `rem` subtraction | −22.56% | −34.03% | −34.03% | 1.52× / 1.17× |
| Add two `px` variables | −22.39% | −33.77% | −33.77% | 1.37× / 1.49× |
| Add a `px` literal | ≈0% | ≈0% | −23.21% | 1.05× / 1.03× |
| Compare `1in` and `96px` | +27.95% | +16.60% | +16.60% | 0.91× / 0.88× |
| Compound units | +8.78% | +1.41% | +1.41% | 0.99× / 0.97× |
| Unitless comparison | +1.43% | +4.12% | +4.12% | 0.82× / 0.92× |
| String addition | +11.03% | +0.82% | +0.82% | 1.01× / 0.95× |

The focused inputs repeat one expression 4,096 times per compile. The literal addition loop sped up **1.33× / 1.34×** with `wide`. It bought only four extra hits on Bootstrap and 87 on Bulma. In the mixed-unit loop, `single` read variables 16,385 times against 12,289 before. The right operand is read once in the failed guard and again on fallback. A follow-up could reuse both borrowed numbers in the existing coercion routine and keep the unitless path short.

These comparisons use four calibrated ABBA rounds per pair, eight warmed samples per side, with all 42 pairs reversed for CPU 5. Linux perf measures user instructions separately by subtracting a shorter batch to remove startup and warmup costs. Deltas agreed to the precision shown. The `wide` build measured 1.04× on Bootstrap in both runs, but its instruction savings closely match `single`. Small timing differences are difficult to interpret on this host.

## Verification

- The [benchmark harness](../../tools/dimensions_bench.py) checked all three variants against experiment 25 on 110 successful inputs in both output styles, including CSS and stderr. Experiment 25 was checked against stock sasso. The [Dart Sass 1.104.1 comparison](../../tools/storage_bench.py) retains two inherited adjustments for compressed Bootstrap banner indentation and the missing empty custom property in `output_guards`.
- The [guards](../../dimensions/guards.scss) change numbers, units and types at shared sites and exercise conversion, compound units, short-circuiting, same-variable reads and literal operands. [Unit tests](../../dimensions/checks.rs) compare ordinary and source-mapped compilation. The single variant passed 242 tests with one ignored.
- The [late failure](../../dimensions/late-error.scss) changes a previously successful subtraction to incompatible units. The [compound failure](../../dimensions/complex-error.scss) compares `px` with `px/s`. All three variants preserved the full prior Rust errors in both styles. The [pinned Dart Sass oracle](../../dimensions/errors.cjs) confirms both messages and line numbers. The [captured columns](dimensions-errors.json) differ from Dart Sass in the reference and candidates alike, 20 vs 17 and 23 vs 18.
- All three variants matched experiment 25 on 13,841 SCSS cases per style with [ordinary optimized flags](dimensions-spec.json) and [benchmark flags](dimensions-timed-spec.json). Each style had 10,724 successes and 3,117 errors. This checks for regressions against the previous experimental compiler.

## Reproduce

Run `python3 tools/dimensions_report.py` to check the captures. Fresh measurements require GNU Make 4.3+, patch, Python 3.12+, Rust 1.100.1, Node, npm, Linux perf user counters and a sibling sasso checkout containing the pin, or set `SASSO_DIR`. Choose available CPU IDs and run the benchmark commands serially.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j3 build/dimensions-retry-run build/dimensions-single-run build/dimensions-wide-run
make -j3 test-dimensions-spec test-dimensions-timed-spec test-dimensions-units
make -j3 test-dimensions
RUNTIME_PERF=1 make bench-dimensions BENCH_ARGS="--cpu 9 --rounds 4"
DIMENSIONS_CONFIRM=1 RUNTIME_PERF=1 make bench-dimensions BENCH_ARGS="--cpu 5 --rounds 4"
make bench-dimensions-total BENCH_ARGS="--cpu 9 --rounds 3"
DIMENSIONS_CONFIRM=1 make bench-dimensions-total BENCH_ARGS="--cpu 5 --rounds 3"
python3 tools/dimensions_report.py build
```

[CPU 9](dimensions.json) · [CPU 5](dimensions-confirm.json) · [Counters](dimensions-counts.json) · [Stock comparison 9](dimensions-total.json) · [Stock comparison 5](dimensions-total-confirm.json)
