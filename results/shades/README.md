# Experiment 34 · Reusing foreground colors across backgrounds

**Bulma requested 9,261 foreground colors from just 147 distinct HSL inputs.** A 64-entry table served 8,834 of those requests. Full-compile instructions fell by 0.85% with HSL reuse alone and 3.015% with all three shortcuts. Median peak RSS fell from 45.83 to 44.07 MiB. Wall time moved in both directions on a busy shared machine.

[Download the interactive replay](model.html) and open it locally to change the workload and capacity. It compares three eviction policies on recorded input sequences. Only the 64-entry clear-on-overflow policy was timed.

Keep [experiment 30](../pathmemo/README.md) as the general benchmark reference. The largest incremental savings here came from reaching an existing result cache sooner. Enlarging the HSL table has little headroom on Bulma. A next experiment could specialize the comparison and ratio calculation as one expression sequence inside the shade-pair loop, preserving the original comparison and division order.

## What the compiler can reuse

[Experiment 32](../profile32/README.md) placed about 29% of Bulma's user cycles in `generate-color-palette`. For each of 21 palettes, Bulma compares 21 background shades with 21 foreground shades. The foreground changes in the inner loop and repeats as the background advances. [Experiment 33](../licm/README.md) only recognized assignments invariant within a single loop. This [Rust prototype](../../shades/cache.rs) starts from experiment 30 and reuses values across loops within one compilation. It contains no framework names or source locations.

| Mode | Additional work avoided |
| --- | --- |
| `off` | Control in the same binary with all three shortcuts disabled |
| `hsl` | Rebuilding an immutable color after the existing numeric intrinsic checks. The key keeps all three IEEE 754 bit patterns and distinguishes unitless from degree hue. Saturation and lightness must be percentages. |
| `channels` | Also repeats fewer color conversions in fused comparisons. The second lookup runs after the existing single-entry cache misses and checks color identity, space and channel index. |
| `all` | Also checks [experiment 7's function cache](../builtins/README.md) before assembling arguments for a single bare color variable. A closure-local identity table remembers only results found in that cache. Both paths recheck the same lexical helper bindings. |

The HSL and channel tables belong to the evaluator. Each eligible closure can acquire one additional result table. Each table allocates lazily, retains at most 64 entries and clears on the next insertion exceeding that limit. Identity keys hold strong references to prevent address reuse. Source maps use the previous implementation.

### Counts per Bulma compile

| Operation | Calls or probes | Distinct inputs at site | Hits |
| --- | ---: | ---: | ---: |
| Background HSL, css-variables.scss line 272 | 441 | 147 | 419 |
| Foreground HSL, line 298 | 9,261 | 147 | 8,834 |
| All eligible HSL calls across the stylesheet | 9,726 | 167 | 9,257 |
| Channel table after single-entry misses | 9,702 | — | 9,233 |

The HSL table is shared across sites. Each site can benefit from earlier calls elsewhere. Of 10,055 calls to `bulmaColorLuminance`, 9,066 used the new identity lookup and 768 seeded it from the previous cache. The remaining 221 took the previous execution path. These results shorten the path to existing hits. They save no additional function bodies. The [observer](shades-counts.json) recorded identical counts in expanded and compressed styles.

## Full compiles

All pairs show CPU 9 / CPU 5. A wall ratio above one means the candidate was faster. Negative instruction or cycle changes mean less work. Each row compares the entire mode with experiment 30. Instructions agree across the two runs to within 0.01 percentage point.

| Bulma 1.0.4 | Wall ratio | User instructions | User cycles in a separate five-way comparison | Peak RSS |
| --- | ---: | ---: | ---: | ---: |
| Experiment 30 | 1.000 | — | — | 45.83 MiB |
| off | 0.933 / 1.097 | +0.29% | −0.38% / −1.15% | 45.86 MiB |
| hsl | 1.068 / 1.027 | −0.85% | −1.46% / −2.14% | 44.63 MiB |
| channels | 0.910 / 1.015 | −1.15% | −2.72% / +0.46% | 44.42 MiB |
| all | 0.967 / 1.027 | −3.015% | −3.91% / −2.65% | 44.07 MiB |

Switching from `off` to `all` in the same executable reduced Bulma instructions by 3.30%, with wall ratios of 1.047 / 0.962. Bootstrap 5.3.8, Font Awesome 6.7.2 and the generated large stylesheet recorded no new hits. Their instruction changes versus experiment 30 were +0.017%, +0.002% and within 0.001% respectively. Even Bootstrap's disabled and enabled controls varied in wall time. There is no reliable framework wall-time win here.

| All shortcuts vs [stock sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a) | Wall ratio | User instructions |
| --- | ---: | ---: |
| Bootstrap | 2.00 / 1.92 | −63.15% |
| Bulma | 3.62 / 3.55 | −78.44% |
| Font Awesome | 0.97 / 1.10 | −1.59% |
| Large stylesheet | 1.05 / 1.10 | −6.35% |

These stock comparisons include the cumulative work through experiment 30. They are separate runs from the incremental comparisons above.

## Where the tables lose

Each [synthetic input](../../shades/work.scss) constructs one base color and then emits 1,024 declarations with a rotating hue, a channel comparison and a numeric function result. Even distinct hue inputs can normalize to the same color. The HSL column counts only inner-loop hits. Wall and instruction changes compare `all` with experiment 30.

| Rotation length | HSL hits | Wall ratio | User instructions |
| --- | ---: | ---: | ---: |
| 1 | 1,023 | 1.234 / 1.184 | −10.51% |
| 21 | 1,003 | 1.115 / 1.130 | −8.80% |
| 64 | 897 | 1.085 / 1.013 | −7.32% |
| 65 | 0 | 0.968 / 1.241 | +2.33% |
| 1,024 | 0 | 0.970 / 0.927 | +4.33% |

With 64 rotating inputs, the extra base color initially displaces one entry. The second clear lets the rotation settle. With 65, every lookup misses. The same-binary control confirms the cost on distinct inputs, with 3.33% more instructions and wall ratios of 0.902 / 0.808.

### Capacity replay

The [trace](shades-trace.json) assigns an integer to each distinct validated HSL key in order of first appearance. The [model](../../tools/shades_model.py) reproduces the observed hit counts at 64 entries on every workload. These are simulated hits, with no timing or memory estimates.

| Bulma capacity | Clear on overflow | Least recently used | Retain first entries |
| --- | ---: | ---: | ---: |
| 21 | 9,264 | 9,265 | 69 |
| 32 | 9,033 | 9,265 | 784 |
| 64 | 9,257 | 9,265 | 2,864 |
| 128 | 9,258 | 9,265 | 7,024 |
| 256 | 9,559 | 9,559 | 9,559 |

Clear-on-overflow depends on where each reset falls within the palette. A larger table can lose hits. At 64 entries, LRU adds only eight hits on Bulma and still misses every time on the 65-color loop. Even an unlimited table could add only 302 hits on Bulma.

## Correctness and measurement

* 249 Rust tests passed, one ignored. The [guards](../../shades/guards.scss) exercise precision, hue units, channel spaces, alternate syntax, aliases, helper replacement, warnings and source maps. A [user-defined hsl](../../shades/shadow.scss) retains its side effects. After a cached helper is [redefined to fail](../../shades/error.scss), both styles match Dart Sass 1.104.1's message and location.
* Four modes matched experiment 30 and stock CSS and stderr on 138 inputs in both styles. The live Dart Sass CSS check uses the two [existing adjustments](../../tools/storage_bench.py) for compressed Bootstrap banner indentation and an empty custom property in `output_guards`.
* The [ordinary](shades-spec.json) and [timing-flag](shades-timed-spec.json) differentials each matched experiment 30 in all four modes on 13,841 UTF-8 SCSS cases per style, including 10,724 successes and 3,117 errors. This checks incremental changes against the experiment baseline.

Measured on 2026-12-19 with Rust 1.100.1 on a shared AMD Ryzen AI MAX+ 395, x86-64 Linux. The Rust builds use the scoped allocator and `-O -Cpanic=abort -Ccodegen-units=1`. Each process reads the entry file once. Each full compile parses, imports, evaluates and emits expanded CSS with fresh caches.

* [Pairwise timing](../../tools/shades_bench.py) uses median warmed time from five calibrated ABBA rounds, ten samples per side. CPU 5 reverses the workload order. Separate Linux perf batches count user instructions, subtracting a shorter batch to remove startup and warmup.
* [Five-way timing](../../tools/shades_cycles.py) alternates mode order over ten passes and counts user cycles and instructions together. Counters include process startup and three compiles. Wall time covers two warmed compiles.
* [Peak RSS](shades-memory.json) uses median Linux VmHWM over five fresh processes per mode on CPU 9, each blocked on output after one compile.

## Reproduce

Check the published results with `python3 tools/shades_report.py` and `python3 tools/shades_model.py`. Fresh measurements need GNU Make 4.3+, patch, Python 3.12+, Node, npm, Linux perf user counters and a sibling sasso checkout containing the pinned revision or `SASSO_DIR`. Pick available CPU IDs. Run the benchmark and trace commands serially.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bulma@1.0.4 bootstrap@5.3.8 @fortawesome/fontawesome-free@6.7.2
make -j4 test-shades-units test-shades test-shades-spec test-shades-timed-spec
make test-shades-trace
RUNTIME_PERF=1 make bench-shades BENCH_ARGS="--cpu 9 --rounds 5"
SHADES_CONFIRM=1 RUNTIME_PERF=1 make bench-shades BENCH_ARGS="--cpu 5 --rounds 5"
SHADES_PAIRED=1 RUNTIME_PERF=1 make bench-shades BENCH_ARGS="--cpu 9 --rounds 5"
SHADES_PAIRED=1 SHADES_CONFIRM=1 RUNTIME_PERF=1 make bench-shades BENCH_ARGS="--cpu 5 --rounds 5"
SHADES_CONTROL=1 RUNTIME_PERF=1 make bench-shades BENCH_ARGS="--cpu 9 --rounds 5"
SHADES_CONTROL=1 SHADES_CONFIRM=1 RUNTIME_PERF=1 make bench-shades BENCH_ARGS="--cpu 5 --rounds 5"
make bench-shades-cycles BENCH_ARGS="--cpu 9 --rounds 5"
SHADES_CONFIRM=1 make bench-shades-cycles BENCH_ARGS="--cpu 5 --rounds 5"
make bench-shades-memory BENCH_ARGS="--cpu 9 --rounds 5"
python3 tools/shades_report.py build
python3 tools/shades_model.py build --write
```

| Raw samples | CPU 9 | CPU 5 |
| --- | --- | --- |
| Experiment 30 | [main](shades.json) | [reverse](shades-confirm.json) |
| Stock | [main](shades-control.json) | [reverse](shades-control-confirm.json) |
| Same executable | [main](shades-paired.json) | [reverse](shades-paired-confirm.json) |
| Five-way | [main](shades-cycles.json) | [reverse](shades-cycles-confirm.json) |
