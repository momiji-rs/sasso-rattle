# Experiment 13 · Native code for numeric SassScript loops

**Native loops cleared 10× against the register VM on the long numeric series.** The same change sped up Bootstrap by **1.03–1.06×** in an already running process. Its two eligible loop sites accounted for too little of the remaining work to deliver a tenfold improvement across the framework. For Bootstrap, try plan reuse first. It delivered nearly half of the observed instruction savings without requiring a training run or a native code generator.

## What changed

All four modes use the **same Rust executable** with experiment 12's compact values, unitless arithmetic, other earlier optimizations and scoped allocator. Each compilation starts with a fresh filesystem importer, parser, AST, evaluator and CSS output. Only the treatment of `@while` inside a function changes.

| Mode | Work per loop invocation |
|---|---|
| `tree` | Evaluate the original statements and expressions. |
| `vm` | Lower the loop to the [experiment 06 register program](../../vm/registers.rs) and interpret it. |
| `reuse` | Lower once per eligible AST site, then rebind variables on every invocation and interpret the program. |
| `native` | Start from the same plan. At first use, match the entire program against the precompiled set. Execute native code on a match and the reusable VM otherwise. |

The [collector and generator](../../tools/aot_generate.py) profile Bootstrap, [series](../../vm/series.scss) and [loop guards](../../vm/guards.scss). Four loop sites produced three unique programs. The generator turns their register operations, conditional branches and back edges into [ordinary Rust arithmetic, conditions and loops](kernels.rs). The linked functions receive fresh register values, including literals. They contain no Sass names, source text or cached results. Changing a literal can reuse a kernel. Changing an operation or a branch target requires a new match.

The [dispatcher](../../aot/dispatch.rs) accepts a narrow subset of unitless operations. It checks binding depths and units each time. A mismatch, unsupported operation or source map request returns control to the evaluator. Writes stay private until a loop completes. The native code counts the same instructions as the VM and checks the 100,000-instruction budget on back edges and exit. A bailout discards all writes and restarts the tree evaluator.

## Full compilation

Ratios divide the baseline median time by the native median time. Each pair gives run A / run B. The last column shows retired user instructions relative to the VM. Both runs agreed to the precision shown.

| Input | Tree / native | VM / native | Reuse / native | Instruction change |
|---|---:|---:|---:|---:|
| Series, 128 outer iterations | 64.42× / 57.25× | 5.93× / 6.44× | 5.49× / 5.33× | −85.81% |
| Series, 640 outer iterations | 139.04× / 160.72× | **13.00× / 12.97×** | 12.63× / 12.63× | −92.52% |
| Bootstrap 5.3.8 | 1.20× / 1.23× | 1.03× / 1.06× | 1.00× / 1.00× | −5.81% |
| Font Awesome 6.7.2 | 0.95× / 0.77× | 0.94× / 0.92× | 0.98× / 1.00× | −0.50% |
| Bulma 1.0.4 | — | 1.04× / 0.84× | — | 0.00% |

On the long series the VM took 584–586 µs and native took 45 µs. Reuse alone sped up this workload by just 1.03×. The gain came mostly from running compiled loops. On Bootstrap, reuse alone cut instructions by 2.81% and native execution cut a further 3.09% relative to reuse. Reuse alone measured 0.95× and 0.98× against the VM in elapsed time. This makes it a candidate for further investigation, with no demonstrated latency win on that framework.

[Run A](aot.json) and [run B](aot-confirm.json) use CPUs 9 and 5 on a shared host. Each pair has six samples per side in ABBA order. The second run reverses the order of pairs within a workload. The raw field `stock_us` denotes the **first mode** in each pair. The timer excludes startup, reading the entry file and one priming compile. It includes imports, evaluation, CSS serialization and result disposal. User instruction counts subtract two perf runs to remove startup and priming.

### One compilation per process

The [CPU 9](aot-process-9.json) and [CPU 5](aot-process-5.json) samples include launch, entry I/O, imports, compilation, output to a null sink and shutdown. Each mode ran six times per input with alternating order. Raw times are in microseconds. Filesystem caches were left warm.

| Input | VM / native, CPU 9 | VM / native, CPU 5 |
|---|---:|---:|
| Series, 128 | 1.12× | 1.20× |
| Series, 640 | **1.72×** | **1.51×** |
| Bootstrap | 0.91× | 1.02× |
| Font Awesome | 1.16× | 0.99× |
| Bulma | 1.06× | 0.91× |

The long series saved roughly half a millisecond per invocation. Launch and I/O dominate much of this short workload. Bootstrap changed from 44.21 to 48.74 ms on CPU 9 and from 43.15 to 42.43 ms on CPU 5. Even Bulma, where the modes perform the same work, varied substantially. These samples do not establish a reliable framework speedup.

## Profile and build cost

[Seven builds](aot-cost.json) measured a median **83.42 ms** to run the three training compilations and extract their programs, **0.58 ms** to generate and write Rust, and **55.95 ms** to build the 8,472-byte Rust archive. The median of the combined durations was **135.77 ms**. Stage medians need not add up to the total. These measurements start with a built collector and installed dependencies.

Building and linking the driver from the ready archive took **34.45 s** in one timed invocation of `make build/aot-run`. That includes the whole Rust compiler prototype, so it cannot be charged entirely to the kernels. Changing the set of kernels currently requires rebuilding that executable. This approach targets a fixed set of loops shipped with the compiler. Generating and compiling Rust during an individual Sass request would cost far more than the work saved.

An earlier dynamic Rust standard library and kernel build aborted on Bulma with an invalid reallocation in all four modes. The failure also occurred with tree evaluation alone. Its cause remains unconfirmed. All reported numbers use a statically linked Rust standard library and kernel archive. There is no separate kernel loading step in this configuration.

## Coverage and checks

The [expanded counters](aot-counts.json) show which paths actually ran. Bootstrap had 1,915 attempts, 1,235 successful native calls and 467,303 executed instructions in those calls. Reusing plans reduced successful lowerings from 1,235 to **two**. There were 55 binding rejections. Font Awesome was held out of training. All 113 eligible calls used the VM. Bulma had zero attempts.

All four modes matched pinned sasso CSS and diagnostics for **24 inputs** in both expanded and compressed styles. The oracle used Dart Sass 1.104.1 for CSS. The only normalization was the existing two-space indentation on four lines of the compressed Bootstrap banner. This check covers 48 input/style pairs and is separate from the full sass-spec suite.

The [held-out test](../../aot/changed.scss) changes names and constants, sends a unit-bearing argument through a previously eligible site, calls an unfamiliar loop twice and reads a global. It recorded two native calls, two VM calls and one rejected binding. The longer series increases the outer bound from 128 to 640 without retraining. The [unit test](../../aot/dispatch.rs) exercises both sides of the fuel threshold against tree evaluation. The suite passed 228 tests with one ignored.

## Reproduce

Measured on 2026-12-19. Use x86-64 Linux, GNU Make 4.3+, GNU patch, Python 3.12+, Node, npm, Rust 1.100.1 and a sibling checkout containing [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a) or set `SASSO_DIR`. Use available CPU IDs and omit `RUNTIME_PERF=1` if user counters are unavailable.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make build/aot/libkernels.rlib
time -p make build/aot-run
make test-aot-units test-aot
RUNTIME_PERF=1 make bench-aot BENCH_ARGS="--cpu 9 --rounds 3"
AOT_CONFIRM=1 RUNTIME_PERF=1 make bench-aot BENCH_ARGS="--cpu 5 --rounds 3"
```
