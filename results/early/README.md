# Experiment 23 · Can a qualified Sass call bind its target once?

**Bulma executed 3.71% fewer user instructions than experiment 22** after resolving module targets at the first successful call. The two elapsed speedups were 1.07× and 0.98×, so the measurements do not establish a consistent time saving. A focused loop calling a re-exported builtin sped up **1.79–1.86×**. Bootstrap and Font Awesome did not reach the new path.

## Measured full compiles

The independent comparison uses `reuse-run all` from [experiment 22](../reuse/README.md) and `early-run forward` from this experiment. Both compile the full SCSS source to expanded CSS. Each speedup is the previous median time divided by the candidate median. Above 1 means faster. Instruction changes are relative to the previous executable.

| Input | Speedup, CPU 9 / 5 | User instructions |
| --- | ---: | ---: |
| Bootstrap 5.3.8 | 1.14 / 1.04 | +0.07% |
| Bulma 1.0.4 | 1.07 / 0.98 | −3.71% |
| Font Awesome 6.7.2 | 0.94 / 0.97 | +0.03% |
| Generated large stylesheet | 1.00 / 0.78 | −0.29% |
| Repeated math square root | 0.94 / 1.12 | −10.27% |
| Repeated math division | 1.07 / 1.10 | −7.76% |
| String template with a literal | 1.33 / 1.28 | −14.75% |
| String template with a changing argument | 1.18 / 1.13 | −9.83% |
| 1,024 distinct label sites | 1.12 / 1.01 | −0.65% |
| Re-exported uppercase function | 1.79 / 1.86 | −36.64% |

Measured 2026-12-19 on a busy shared AMD Ryzen AI MAX+ 395 running x86-64 Linux, Rust 1.100.1. The driver reads the entry file once per process, then parses, evaluates, imports and emits anew. The harness takes six warmed in-process samples per executable per CPU in three calibrated ABBA rounds. CPU 5 reverses workload and switch order. Linux perf records user instructions separately, subtracting a shorter batch to remove fixed launch and warmup costs. The two runs agreed on instruction changes to the precision shown in this table. Elapsed times varied substantially, including on the two inputs with no eligible calls. Treat small changes in time as inconclusive.

## What gets resolved

A call such as `color.channel($c, "red", $space: rgb)` can reach several layers in [experiment 22](../reuse/README.md). The fixed-argument specialization checks the namespace, the fused operations may check it again, and the ordinary dispatcher looks it up on a miss. A user module adds a search for the exported function. These operations happen even when the operands change but the target stays the same.

This experiment changes generated copies of the [pinned Rust compiler](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). The [generator](../../tools/early_source.py) starts with the combined single-entry caches from experiment 22.

| Mode | Change |
| --- | --- |
| `base` | Leave early resolution disabled. Includes the added AST field and version bookkeeping. |
| `single` | Resolve the namespace once per eligible visit. Pass a known builtin owner to all three paths or call the user function directly. Missing and forwarded members still fall back. |
| `builtin` | Add a per-site cache of the builtin module owner. Argument evaluation and builtin member dispatch stay live. |
| `bound` | Also remember a weak handle to a resolved user function, including ordinary user functions exposed through a forward. |
| `inline` | Extend `bound` with up to three positional string arguments on the stack for already compiled string templates. |
| `forward` | Extend `bound` with the original module and member names for re-exported builtins. Use normal argument handling throughout. |

The [resolver](../../early/resolve.rs) remembers the first successful target at each AST site. It checks the identities of both copy-on-write namespace tables against weak references. Replacing a table or mutating it via `Rc::make_mut` invalidates the old identity. A weak reference keeps an address from being recycled while the site still remembers it. The site never owns a user closure.

Function frames can change independently of the namespace tables. Both user and forwarded targets therefore check an evaluator-wide generation incremented on function definitions and when merging forwarded functions. Saturation disables these hits. This conservative check can reject unaffected targets. An invalidated site resolves against the current environment without overwriting the original record. No argument values or function results are cached by this mechanism.

Bare calls, plain CSS, source maps and calls inside `@supports` declarations keep the previous resolution path. For a direct builtin the cache resolves only its namespace. Canonical member spelling, argument checks and warnings still run where required. Forwarded builtin calls share the existing invocation code, including the evaluator-dependent `sass:meta` operations and the original error span. A forwarded builtin reached through a user module still gives precedence to a user function.

The inline experiment requires an existing template plan, no host functions and only simple string literals or string-valued lexical reads. It re-reads variables in the caller and lets the renderer validate live helper definitions and fetch current module variables. Unsupported arguments, named arguments and splats take the existing path. This variant can help a fresh site if an earlier site has already compiled a plan for the same closure.

## Reuse during full compilation

The [counters](early-counts.json) are collected separately from the timing runs. These are successful resolution attempts in expanded mode, grouped by path. The inline count overlaps user calls.

| Input | Builtin hits / visits | User hits / visits | Forwarded builtin hits / visits | Inline argument calls |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap 5.3.8 | — | — | — | 0 |
| Bulma 1.0.4 | 64,448 / 64,573 | 16,931 / 18,460 | — | 2,004 |
| Font Awesome 6.7.2 | — | — | — | 0 |
| Generated large stylesheet | 5,597 / 5,600 | — | — | 0 |
| Repeated string template | — | 4,095 / 4,096 | — | 4,095 |
| Changing string argument | — | 4,095 / 4,096 | — | 4,095 |
| Distinct label sites | — | 0 / 1,024 | — | 1,023 |
| Re-exported uppercase function | — | — | 4,095 / 4,096 | 0 |

Bulma reused **81,379 of 83,033 targets (98.0%)**. The largest contributors included 19,836 hits on `channel`, 12,128 on `div` and 10,047 on `bulmaColorLuminance`. Sixteen invalidations fell back to fresh resolution. The other two framework entrypoints made no eligible qualified calls, so they measure the overhead of carrying the change.

## Separating lookup from argument handling

These comparisons use `base` in the **same executable** as the reference. They isolate the individual switches while keeping the AST layout, version updates and code generation fixed. In the raw captures only `vs_reuse` compares independent executables.

| Case | Mode | Speedup, CPU 9 / 5 | User instructions |
| --- | --- | ---: | ---: |
| Bulma | single | 1.03 / 0.97 | −1.71% |
| Bulma | builtin | 1.04 / 1.05 | −3.68% |
| Bulma | bound | 1.06 / 0.97 | −4.49% |
| Bulma | inline | 1.05 / 1.02 | −3.99% |
| Bulma | forward | 1.07 / 0.96 | −4.49% |
| Repeated literal label | bound | 1.42 / 1.24 | −16.35% |
| Repeated literal label | inline | 1.33 / 1.44 | −24.50% |
| Changing label | bound | 1.10 / 1.23 | −10.96% |
| Changing label | inline | 1.24 / 1.12 | −16.14% |
| Re-exported uppercase | bound | 0.93 / 0.98 | +7.51% |
| Re-exported uppercase | forward | 1.72 / 1.85 | −37.53% |

Each repeated case executes 4,096 calls. The plain `bound` path checked for a user function and then repeated the search in the ordinary dispatcher on every re-exported builtin call. Remembering the forwarded names removes that duplicate search and repeated prefix handling. The inline string argument shortcut helped the label loop, but only 2,004 Bulma calls used it. Across Bulma, enabling the shortcut gave back 0.50 percentage points of the instruction savings.

**Decision.** Keep `forward` as the candidate for subsequent experiments. Reusing targets addresses only one part of a call. Even with 98% reuse, the impact on full framework compiles falls far short of 10×. The next useful test is to profile which builtin argument shapes still reach general evaluation, particularly the 5,149 repeated `slice` targets and the calls with nested expressions. Compare the cost of evaluating arguments with the builtin operations themselves before adding more special cases.

## Correctness

- All six modes matched experiment 22 on [13,841 pinned SCSS inputs](early-spec.json) in expanded and compressed styles, including success or failure, CSS, errors and stderr. Each style produced 10,724 successes and 3,117 errors. The reference is the earlier Rust driver and inherits its [known deep nesting differences from Dart Sass](early-overflow.json).
- [Guard cases](../../early/guards.scss) cover a common alias with different meanings in the caller and callee, `@content`, forwarded user and builtin members, underscore spelling, introspection, changing a module variable, redefining a function, named arguments and splats.
- The [late failure](../../early/late-error.scss) calls a re-exported list member with an invalid index on the third visit. On 2026-12-19 Dart Sass 1.104.1 and the Rust reference reported the same invalid index at line 4, column 18 in both styles. The differential checks the full error against experiment 22.
- [Two additional unit tests](../../early/checks.rs) keep a parsed call node and swap the `@use` statement between evaluators. One switches `ns.length` from list to string semantics. The other removes a previously exported user function. The test driver passed 236 tests with one ignored.
- The [benchmark harness](../../tools/early_bench.py) also compared the six modes with the previous executable on 90 successful inputs in both styles, checking CSS and diagnostics. It checks stock CSS against Dart Sass 1.104.1 with [two inherited adjustments](../../tools/storage_bench.py) for compressed Bootstrap banner indentation and the missing empty custom property in `output_guards`.

## Reproduce

Run `python3 tools/early_report.py` from the repository root to check the published captures. For fresh captures use GNU Make 4.3+, patch, Python 3.12+, Rust 1.100.1, Node, npm, Linux perf with user instruction counters and a sibling sasso checkout containing the pinned revision, or set `SASSO_DIR`. The spec harness fetches its pinned checkout into `build/`. Choose available CPU IDs and run the two benchmarks serially.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j3 build/early-run build/early-spec build/reuse-run
make test-early-units test-early-spec test-early
RUNTIME_PERF=1 make bench-early BENCH_ARGS="--cpu 9 --rounds 3"
EARLY_CONFIRM=1 RUNTIME_PERF=1 make bench-early BENCH_ARGS="--cpu 5 --rounds 3"
python3 tools/early_report.py build
```

[CPU 9 measurements](early.json) · [CPU 5 measurements](early-confirm.json) · [Resolution counts](early-counts.json)
