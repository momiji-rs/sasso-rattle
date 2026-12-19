# Experiment 37 · When can an @each loop stop testing a map?

**The compiler skipped 9,180 of 9,261 iterations in Bulma's fallback palette loop.** It still ran all 81 necessary branches. Full compilation used 4.64% fewer user instructions than [experiment 36](../scan/README.md) in both CSS styles. Removing the redundant loop by hand in a temporary source tree saved only a little more.

The best controlled result was **10.52–10.56×** against experiment 36 on a stylesheet dominated by repeated tests of a key already present. Real framework compiles have other costs. Bootstrap, Font Awesome and the large synthetic stylesheet had no matching loops.

## Why the suffix can disappear

After searching for accessible color combinations, Bulma 1.0.4 loops over all 21 shades again. The only statement asks whether the current **background** key is missing from a map. The check reads neither foreground loop variable. If the key is already present, the body does nothing, and binding the next foreground cannot change the answer. If the key is absent, the selected branch inserts it.

The [Rust implementation](../../tailguard/plan.rs) needs no knowledge of palettes, key names or insertion. It accepts a single `@if` without an alternative. The condition must be a qualified `map.has-key` call or its equality or inequality comparison with a boolean. The two positional arguments must be bare variables distinct from every loop binding. The [integration](../../tools/tailguard_source.py) operates on the already evaluated collection and keeps the usual scope and error cleanup.

1. Resolve the current module, check that no closure retains the loop frame and use the existing builtin path to read both variables.
2. If the test is false, discard the remaining iterations. The body cannot change either input and no other statement can run.
3. If true, bind the item and execute the original branch in a fresh semi-global scope. Recheck all inputs and the callee at the next item. No assumption about monotonic updates is needed.
4. If the probe cannot answer on the first item, run that iteration normally and try once more. This handles an empty list becoming a map. A later failed probe resumes normal interpretation at the same item. Errors propagate immediately.

Single items, source maps, host functions, plain CSS and supports declarations bypass the optimization. A shadowing user module cannot take the builtin shortcut. Interpolation, named arguments, splats, extra statements, `@else` and references to loop variables disqualify the pattern.

## Which test to keep

| Mode | Policy | Bulma items skipped | Instructions vs experiment 36 |
| --- | --- | ---: | ---: |
| `off` | Use experiment 36's evaluator in this binary | 0 | +0.034% |
| `before` | Probe once before binding any items | 7,560 | −3.787% |
| `after` | Run the first iteration normally, then probe | 8,820 | −4.393% |
| `both` | Probe before and after the first iteration | 9,180 | −4.608% |
| `stream` | Use the probe directly for every selected branch | 9,180 | −4.636% to −4.637% |

Of 441 loops, 360 stopped before binding an item and 81 stopped immediately after one insertion. The streaming version made 522 direct checks. Compared with `off`, expression visits fell from 152,929 to 134,407 and calls to the statement interpreter from 23,749 to 14,488. All modes pushed 13,199 scopes. [Counters](tailguard-counts.json)

### Source-level control

The [control script](../../tools/tailguard_control.py) copied Bulma's Sass tree to two temporary directories. In one it removed just the redundant loop header and closing brace, leaving the conditional in place with the same line numbers. This edit is specific to this input and assumes the known nonempty palette. Both versions produced byte-identical CSS with Dart Sass 1.104.1 and with both evaluator modes, expanded and compressed. The warning check normalized the temporary directory name.

| Bulma input | Instructions with `off` | Instructions with `stream` |
| --- | ---: | ---: |
| Original | 307,355,112 | 293,000,048 |
| Loop removed | 292,637,206 | 292,637,469 |

The optimization recovered **97.53%** of the instruction savings from editing the source. The remaining difference was about 0.12% of the original instruction count. Further specialization of this particular loop has limited value. These [medians](tailguard-control.json) use four processes per combination on CPU 7. The counters include startup and five compiles per process, divided by five.

## Controlled inputs

The [workload](../../tailguard/work.scss) uses 2,048 items in 64 loops of 32, or 1,024 loops of two in the short case. Wall ratios divide reference time by candidate time. Pairs list CPUs 9 and 5. The instruction columns compare each policy to `off` in the same binary.

| Case | Items skipped by `stream` | Wall ratio vs experiment 36 | `both` instructions | `stream` instructions |
| --- | ---: | ---: | ---: | ---: |
| Key present with null value | 2,048 | 10.521 / 10.558 | −90.55% | −90.54% |
| First item inserts key | 1,984 | 4.791 / 4.685 | −79.86% | −81.82% |
| First item changes empty list to map | 1,984 | 4.751 / 4.077 | −78.88% | −78.87% |
| Third item inserts key | 1,856 | 3.379 / 3.423 | +3.11% | −74.29% |
| Every item runs the branch | 0 | 1.205 / 1.271 | +2.55% | −13.77% |
| Both items run the branch | 0 | 1.122 / 1.058 | +28.99% | −6.55% |
| Key is a loop variable | 0 | 1.030 / 1.004 | +0.24% | +0.24% |

The two probes in `both` duplicate work when the condition stays true. Consuming the result directly avoids that overhead, even if no iteration is skipped. The remaining cost in the alias case comes from checking an ineligible pattern.

## Full compiles

Comparisons use `stream` and expanded CSS unless marked compressed. The stock rows include the effects of earlier experiments. None of these measurements use Dart Sass as the timing reference.

| Input | Reference | Wall ratio, CPU 9 / 5 | Instructions |
| --- | --- | ---: | ---: |
| Bulma | Experiment 36 | 1.100 / 1.027 | −4.64% |
| Bulma compressed | Experiment 36 | 1.084 / 0.969 | −4.64% |
| Bulma | Same binary, `off` | 1.014 / 0.936 | −4.67% |
| Bootstrap | Experiment 36 | 1.078 / 0.987 | +0.05% |
| Bootstrap compressed | Experiment 36 | 0.916 / 0.980 | +0.05% |
| Bulma 1.0.4 | Stock sasso | 4.830 / 4.296 | −82.21% |
| Bootstrap 5.3.8 | Stock sasso | 1.896 / 2.071 | −63.10% |
| Font Awesome 6.7.2 | Stock sasso | 0.897 / 1.055 | −1.50% |
| Large | Stock sasso | 0.854 / 1.520 | −6.26% |

Wall times varied substantially on this shared host. Even switching between `off` and `stream` on Bootstrap, which skips zero iterations, gave ratios of 0.977 and 1.107 at unchanged instruction counts. A second measurement alternated longer Bulma batches within the same executable. Each sample times 12 warmed compiles. Counters include startup and one extra warmup compile.

| CPU | Median paired wall ratio | Faster pairs | Change in median user cycles | Pairs with fewer cycles |
| --- | ---: | ---: | ---: | ---: |
| 9 | 1.021× | 13/20 | −3.27% | 16/20 |
| 5 | 1.018× | 12/20 | −2.29% | 17/20 |

All 40 long pairs used fewer instructions. The evidence supports a modest wall improvement on Bulma, with much less certainty than the instruction result. The next useful step is to profile this combined evaluator again before choosing another specialization.

## Correctness

* Five policies matched experiment 36 and stock CSS and stderr on 157 inputs in expanded and compressed styles. The live Dart Sass 1.104.1 CSS comparison retains [two existing adjustments](../../tools/storage_bench.py) for Bootstrap's compressed banner and an empty custom property in `output_guards`. The [second-iteration error](../../tailguard/error.scss) matched Dart Sass's message and start position.
* The [generated matrix](../../tools/tailguard_bench.py) crosses five condition forms, four starting map states, five updates and two collection types. Its CSS matched Dart Sass byte for byte. Across 200 loops of three items, `stream` skipped 298 items and ran 168 selected branches directly. The rest used normal evaluation. Sixteen loops stopped after two items.
* The [guard fixture](../../tailguard/guards.scss) covers a user module with its own `has-key`, an argument with a side effect, key and map mutation, hyphen and underscore aliases, an `@else` and a second statement. [Rust tests](../../tailguard/checks.rs) also compare warning order, mapped CSS, source maps and mapped errors. The test binary passed 255 tests with one ignored.
* [Ordinary builds](tailguard-spec.json) and [timing builds](tailguard-timed-spec.json) agreed with experiment 36 on 13,841 UTF-8 SCSS inputs per policy and style, including 10,724 successes and 3,117 errors. This measures regressions against the previous evaluator. Its existing Dart Sass differences remain.

## Reproduce

Measured 2026-12-19 on a shared AMD Ryzen AI MAX+ 395 under x86-64 Linux with Rust 1.100.1. Builds use the scoped allocator and `-O -Cpanic=abort -Ccodegen-units=1` for timing. Each process reads the entry file once. Each compile parses, imports, evaluates and emits CSS with fresh evaluator state.

[Pairwise comparisons](../../tools/tailguard_bench.py) use five calibrated ABBA rounds and ten warmed samples per side. CPU 5 reverses the case order. Linux perf measures user instructions in separate processes with a shorter batch subtracted to remove startup and warmup. Some checks ran on other cores during the pairwise runs. The [long comparisons](../../tools/tailguard_cycles.py) alternate command order across 20 pairs per CPU.

Run `python3 tools/tailguard_report.py` to verify checked-in samples and recompute ratios. Fresh captures require GNU Make 4.3+, patch, Python 3.12+, Node, npm, Linux perf with user counters and a sibling sasso checkout containing the pinned revision or `SASSO_DIR`. Use available CPU IDs and run benchmark commands serially.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j5 test-tailguard-units test-tailguard test-tailguard-spec test-tailguard-timed-spec
for group in previous paired stock; do
  TAIL_GROUP=$group RUNTIME_PERF=1 make bench-tailguard BENCH_ARGS="--cpu 9 --rounds 5"
  TAIL_GROUP=$group TAIL_CONFIRM=1 RUNTIME_PERF=1 make bench-tailguard BENCH_ARGS="--cpu 5 --rounds 5"
done
make bench-tailguard-cycles BENCH_ARGS="--cpu 9 --rounds 10"
TAIL_CONFIRM=1 make bench-tailguard-cycles BENCH_ARGS="--cpu 5 --rounds 10"
make bench-tailguard-control BENCH_ARGS="--cpu 7 --rounds 4"
python3 tools/tailguard_report.py build
```

| Raw samples | CPU 9 | CPU 5 |
| --- | --- | --- |
| Experiment 36 | [main](tailguard-previous.json) | [reverse](tailguard-previous-confirm.json) |
| Same binary | [main](tailguard-paired.json) | [reverse](tailguard-paired-confirm.json) |
| Stock | [main](tailguard-stock.json) | [reverse](tailguard-stock-confirm.json) |
| Long batches | [main](tailguard-cycles.json) | [reverse](tailguard-cycles-confirm.json) |
