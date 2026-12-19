# Experiment 06 · SassScript slots and bytecode

**Whole numeric loops are the promising boundary for Bootstrap.** The first run took 44.87 ms with stock sasso and 32.25 ms with loop bytecode. A smaller expression interpreter reached two thirds of Bootstrap's expression nodes and still lost time. More coverage alone did little while every intermediate result still passed through a full Sass value.

The experiment keeps Rust, the allocator and the CSS writer fixed across four variants of [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). All patches apply to private copies in `build/`. This isolates runtime architecture from language and toolchain effects.

## Full compilation

Each cell gives stock median time divided by candidate median time, then the change in retired user instructions relative to its own stock control. Values above 1× mean faster compilation. A negative percentage means fewer instructions.

| Input | Slots | Slots + expression VM | Loop VM alone |
|---|---:|---:|---:|
| Bootstrap 5.3.8 | 1.06× / −8.7% | 0.96× / −4.8% | **1.39× / −34.7%** |
| Bulma 1.0.4 | 0.99× / −6.3% | 1.07× / −4.7% | 0.98× / +0.02% |
| Font Awesome 6.7.2 | 1.05× / −1.8% | 1.01× / −1.1% | 1.03× / −1.9% |
| Synthetic numeric series | 1.05× / −12.0% | 0.84× / −4.5% | **15.27× / −93.1%** |

The [full run](vm.json) includes all 15 workloads and every timing sample. Individual timings varied on this shared host, including the separate stock controls. Differences of a few percent need replication. The [series fixture](../../vm/series.scss) calls a small function ten times, each with 128 outer iterations and five inner iterations. It deliberately spends most of its time in eligible code.

### Repeat and combined build

The [second run](vm-confirm.json) repeated slots and loop bytecode and added their combination. All timings were taken on 2026-12-19 on a Ryzen AI MAX+ 395 with Rust 1.100.1. Each build has eight samples per workload in the first run and ten in the second.

| Input | Slots | Loop VM alone | Slots + loop VM |
|---|---:|---:|---:|
| Bootstrap | 1.02× / −8.7% | **1.42× / −34.7%** | 1.24× / −36.6% |
| Bulma | 1.09× / −6.3% | 0.84× / +0.02% | 1.06× / −6.3% |
| Font Awesome | 1.01× / −1.8% | 1.08× / −1.9% | 0.97× / −3.5% |
| Synthetic numeric series | 1.17× / −12.0% | **17.19× / −93.1%** | 15.93× / −93.2% |

Bootstrap's loop-only time went from 48.46 ms to 34.17 ms on repetition. Both rounds cut retired instructions by 34.7%. The combined build saved an additional 1.9 percentage points of instructions relative to stock. Its separate stock baseline was 65.58 ms, so these timings cannot reliably rank the two builds. The Bulma loop-only slowdown deserves a quieter rerun. It had zero eligible entries, nearly identical instruction counts and highly variable timings. Stock Bulma alone ranged from 114 to 182 ms across the three pairs in the second run.

For a production trial, start with the bounded numeric loop path and test against the full compatibility suite. For Bulma, profile repeated built-in calls and their argument handling before extending the bytecode language. The current evidence supports a tenfold gain only on the focused numeric workload.

## Which work moved?

| Input | Cached slot hits / variable reads | Expression VM share of nodes | Completed loop regions / attempts | Loop instructions executed |
|---|---:|---:|---:|---:|
| Bootstrap | 387,824 / 423,259 (91.6%) | 67.3% | 1,235 / 1,915 | 467,303 |
| Bulma | 725,304 / 802,121 (90.4%) | 23.5% | 0 / 0 | 0 |
| Font Awesome | 7,882 / 14,521 (54.3%) | 25.6% | 113 / 116 | 2,900 |

The [counters](vm-coverage.json) come from separate untimed binaries. The first two columns describe the slots + expression VM build. A variable read means an unqualified `Expr::Var`. Node count adds executed opcodes to AST evaluator calls and subtracts one shared root per program run. The last two columns describe the independent loop build. One attempt covers a dynamic function-body `@while` entry. A completed region absorbs any nested loops, including their iterations. A rejected outer loop can lead to further attempts on inner loops. The last column counts VM operations, distinct from hardware instructions.

### Three implementations

* [Slots](../../vm/slots.rs) keep up to eight local bindings in a vector. A read caches the last slot index, walks the lexical chain from the inside out, and checks the binding name before using it. On a miss it scans the small frame. Larger frames and module globals use hash tables. A spare byte in the variable node keeps the 32-byte AST limit intact.
* [Expression bytecode](../../vm/tape.rs) adds a postfix interpreter to slots. The second evaluation of a binary site tries to compile numbers, variable reads, parentheses and eager binary operations. The cache lives with the boxed left operand, adding storage per binary site. The stack still holds full Sass values and uses stock operator semantics. Short-circuit operators, user calls and other unsupported shapes stay in the AST interpreter.
* [Loop bytecode](../../vm/registers.rs) starts from stock. Each eligible function-body `@while` lowers once per invocation into a register program with branches. Local unitless numbers are read once, arithmetic stays in `f64`, and results are written back only on success. It accepts nested loops, simple conditionals, scratch bindings, addition, subtraction, multiplication and ordered comparisons. Both sides of a conjunction must be pure numeric predicates. There is no recognition of framework names or source strings. Bootstrap's long division loop in `scss/_functions.scss` is an example of this shape.

The loop compiler rejects source maps, globals, calls, units, conditional declarations of new locals and unsupported operations. It caps nesting, registers and program size. If the VM spends 100,000 instruction steps, it discards its private state and runs the stock loop from the original bindings, preserving the stock iteration limit. Rejection and retries have a cost. The fourth build combines slots with this loop VM.

## Validation

Each variant matched stock byte for byte on 16 files in expanded and compressed modes, including [fallback checks](../../vm/guards.scss). Pinned Dart Sass 1.104.1 matched 31 of 32 stock outputs. Compressed Bootstrap retains the [known eight extra spaces in the banner](../runtime/framework-css.json). Both exact digests are required. Guard counters show eight attempted loops, six lowered and five completed. The long countdown exhausts the step budget. The separate [96-case grid](../../tools/vm_matrix.py) varies bounds, comparisons, steps, numbers and units and checks a global write. Both output styles matched Dart Sass and stock across all variants. Each candidate passed 227 upstream Rust unit tests with one ignored.

These checks cover CSS for the selected inputs. They leave full sass-spec conformance, diagnostic equivalence, stack-limit behavior, source maps and peak memory unverified. The patches stay experimental.

## Reproduce

Use a sibling checkout of sasso containing the pinned commit, the Rust toolchain in this repo, GNU Make 4.3+, GNU patch, Python 3.12+, Node and npm. Set `SASSO_DIR` to select another checkout. Choose a CPU allowed by the host. Omit `RUNTIME_PERF=1` if Linux perf counters are unavailable.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bootstrap@5.3.8 bulma@1.0.4 @fortawesome/fontawesome-free@6.7.2
make -j6 test-vm test-vm-units
RUNTIME_PERF=1 make bench-vm BENCH_ARGS="--cpu 9 --rounds 4"
VM_CONFIRM=1 RUNTIME_PERF=1 make bench-vm BENCH_ARGS="--cpu 9 --rounds 5"
```

The [driver](../../runtime/framework.rs) reads the entry source once, warms up once per process, then times full expanded compilations with a fresh importer, URL diagnostics and ScopedAlloc. Timings include parsing, imports, evaluation and CSS generation. Every timed process returns its warmup CSS for comparison and consumes timed outputs through `black_box`. The [harness](../../tools/runtime.py) uses ABBA order and separate iteration calibration for each binary. It estimates instructions per compile by subtracting one timed iteration from N+1 in separate processes and dividing by N. Reports are written to `build/`.
