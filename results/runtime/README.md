# Experiment 05 · Where can a Sass runtime get 10× faster?

[Run A](2026-12-19-a.json) · [Run B](2026-12-19-b.json) · [Framework A](2026-12-19-frameworks-a.json) · [Framework B](2026-12-19-frameworks-b.json) · [繁體中文摘要](../../README.zh-TW.md)

**Tenfold gains are possible on specific workloads.** We isolated three changes in Rust to hold the compiler toolchain and allocator constant. The first two run inside copies of [sasso 0.23.3](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). The third is a separate generator for trusted component recipes. No changes are installed in sasso. This experiment makes no Rust versus Rattle speed claim.

## Real projects first

Neither patch reached its fast path on any of the three frameworks. [Counters in separate builds](coverage.json) show why the focused results do not predict general compilation speed. Across Bootstrap and Bulma, **0 of 60,426** map lookups used the index. Font Awesome made no such lookups. Across all three entries, **0 of 70,788** function-body checks qualified for integer specialization. For comparison, the 8,192-key test used the index 8,184 times and all 64 scope calls used the numeric path.

Bulma took longer in both loop-patch runs. Font Awesome appeared faster. Neither effect can be attributed to executing the specialized loop, since it never ran there. The instruction ratios were within 0.3% of parity. Code layout, extra checks and shared-host timing remain possible factors.

For both tables, **higher ratios are better**. Each ratio divides stock by candidate. The two time columns show run A medians in milliseconds. Speed and instruction ratios give A / B. The times include a full expanded compilation from an in-memory entry. For the framework runs a new filesystem importer resolves dependencies on each compile.

| Change | Input | Stock ms | Candidate ms | Speed A / B | Instruction ratio A / B |
|---|---|---:|---:|---:|---:|
| index | `bootstrap` | 86.4553 | 89.5331 | 0.97× / 0.99× | 1.00× / 1.00× |
| index | `bulma` | 231.8664 | 226.1813 | 1.03× / 0.98× | 1.00× / 1.00× |
| index | `fontawesome` | 7.0637 | 7.2323 | 0.98× / 0.99× | 1.00× / 1.00× |
| fold | `bootstrap` | 88.2731 | 89.5577 | 0.99× / 0.99× | 1.00× / 1.00× |
| fold | `bulma` | 230.9074 | 242.4498 | 0.95× / 0.88× | 1.00× / 1.00× |
| fold | `fontawesome` | 6.6371 | 6.4737 | 1.03× / 1.16× | 1.00× / 1.00× |

Bootstrap 5.3.8, Bulma 1.0.4 and Font Awesome Free 6.7.2 came from pinned npm packages. [Both compiler candidates](../../tools/frameworks.py) matched stock sasso byte for byte on all six combinations of entry and output style. Dart Sass 1.104.1 matched five. In compressed Bootstrap, sasso retains two extra spaces on each of four lines of the license banner. The rest of that stylesheet is identical. The harness checks the exact difference and rejects any additional change. See [CSS digests](framework-css.json) and the [existing sasso divergence](https://github.com/momiji-rs/sasso/blob/e7d331a41739d2db008e5f58fa3f92bb03ccae2a/docs/dart-sass-divergences.md#L263).

### What to investigate next

[Linux cycle samples](runtime-profile.json) put `eval_expr_inner` at 9.54% of Bootstrap, 8.10% of Bulma and 6.83% of Font Awesome. String-to-Value hash table lookups also appear near the top on all three. These are internal Rust hash tables, distinct from Sass map values. A better general candidate is to resolve variable names to frame slots for stable lexical environments, with dynamic lookup retained for module forwarding and global writes. Measure hit rates on these same inputs before building a larger interpreter. A 10× gain requires eliminating 90% of elapsed time even if the replacement costs nothing.

## Three ways to remove repeated work

### 1. Index string keys on demand

Scanning an ordered map once per key makes a complete traversal with repeated lookups quadratic. The [index patch](../../runtime/map-index.patch) stores the position of the first matching string, independent of quotedness. The ordered vector remains authoritative. Numeric, color and structural keys keep the original Sass equality rules. Copy-on-write clones start with no index, and mutable access invalidates it.

The prototype starts indexing on the ninth string lookup on maps with at least 64 entries. These are tuning choices. The index adds storage and can cost more when writes repeatedly invalidate it. The map equality case benefits because it probes the other map for every key. Building the same 2,048-entry icon map and querying it once shows little change. The `icon_reads` and `icon_equality` inputs use the same map literal with extra work appended. The `get_N` series generates N distinct string keys and queries every key once.

### 2. Lower a numeric loop to typed slots

The [reduction prototype](../../runtime/reduction.rs) recognizes a narrow function body after parameter binding. It accepts a fresh local accumulator, one ascending `@for`, and a return of the accumulator. It supports an optional temporary and a two-way branch testing an integer expression against zero. It resolves lexical reads and lowers arithmetic to a small array of slots once per call. The loop performs checked integer operations instead of general Sass evaluation and repeated scope lookups.

Unsupported syntax, units, fractions, unsafe signed-zero cases, overflow and unsupported bounds fall back to the original evaluator. Speculation does not write the Sass environment. The scope workload calls a 31-iteration function 64 times. The shorter, longer, overflow and unrelated controls show where the specialization stops helping. Real-world functions with different shapes usually take the fallback.

### 3. Render one representative per color

The [component generator](../../runtime/components.rs) is an explicit caller contract. For a trusted recipe, the first list holds pairs of ASCII identifiers and literal hex colors. A row emits independent rules. Its name appears only as literal interpolation, including in the first class. There can be no dependence on row order, selector interactions, effects or arbitrary transformations of the name. The shape checks alone cannot prove these properties. **Never apply this transformation automatically to arbitrary SCSS.** It targets CSS only, with no source maps or diagnostic equivalence.

The generator compiles one reduced stylesheet with a unique marker per distinct color, splits output into fragments and inserts the actual names in source order. It falls back when more than half the rows would need new templates. The `fresh` path constructs an empty cache for every compilation. The original `large` input expands 400 components from 16 colors. The palette sweep varies the number of colors while keeping 400 rows. A second, simpler badge recipe has 320 rows and eight colors.

The `edit` row measures **two renders** per iteration. It alternates the original input with an edit to the first name after warming both. The cache holds fragments by color for one recipe and output style. It still reconstructs both complete strings. This models a narrow editor workload. It does not measure general incremental Sass builds.

## Focused workloads and controls

| Change | Input | Stock ms | Candidate ms | Speed A / B | Instruction ratio A / B |
|---|---|---:|---:|---:|---:|
| index | `get_32` | 0.0145 | 0.0144 | 1.01× / 1.01× | 1.00× / 1.00× |
| index | `get_64` | 0.0292 | 0.0239 | 1.22× / 1.22× | 1.23× / 1.23× |
| index | `get_512` | 0.5162 | 0.1711 | 3.02× / 3.08× | 3.20× / 3.20× |
| index | `get_2048` | 10.5571 | 1.1707 | 9.02× / 7.86× | 9.22× / 9.22× |
| index | `get_8192` | 103.7354 | 3.0870 | 33.60× / 36.88× | 37.57× / 37.57× |
| index | `icon_reads` | 5.9522 | 0.7379 | 8.07× / 7.39× | 9.22× / 9.22× |
| index | `icon_equality` | 6.3077 | 0.5629 | 11.21× / 11.23× | 17.77× / 17.77× |
| index | `mutate_512` | 0.1350 | 0.1380 | 0.98× / 0.97× | 0.97× / 0.97× |
| index | `large_map_literal` | 0.3008 | 0.3033 | 0.99× / 1.00× | 1.00× / 1.00× |
| index | `each_map` | 0.2567 | 0.2570 | 1.00× / 1.01× | 1.00× / 1.00× |
| index | `large` | 8.4345 | 8.9979 | 0.94× / 0.99× | 1.00× / 1.00× |
| index | `user_functions` | 1.7260 | 1.6527 | 1.04× / 0.99× | 1.00× / 1.00× |
| fold | `scope_5` | 0.1514 | 0.1588 | 0.95× / 1.02× | 0.98× / 0.98× |
| fold | `scope` | 0.8266 | 0.0541 | 15.27× / 11.87× | 8.55× / 8.55× |
| fold | `scope_128` | 4.0248 | 0.1844 | 21.82× / 20.59× | 12.91× / 12.91× |
| fold | `scope_512` | 15.7706 | 0.6056 | 26.04× / 37.82× | 14.81× / 14.81× |
| fold | `triangular` | 0.5205 | 0.0376 | 13.83× / 15.60× | 10.34× / 10.34× |
| fold | `overflow` | 0.8342 | 0.9328 | 0.89× / 0.99× | 0.97× / 0.97× |
| fold | `arithmetic` | 0.5818 | 0.5820 | 1.00× / 1.02× | 1.00× / 1.00× |
| fold | `large` | 8.4741 | 8.1981 | 1.03× / 1.01× | 1.00× / 1.00× |
| fold | `user_functions` | 1.3056 | 1.3257 | 0.98× / 1.01× | 1.00× / 1.00× |
| fresh | `large` | 7.0944 | 0.3296 | 21.52× / 25.50× | 16.54× / 16.54× |
| fresh | `palette_1` | 6.1293 | 0.0757 | 81.02× / 86.60× | 53.58× / 53.58× |
| fresh | `palette_4` | 7.7262 | 0.1280 | 60.38× / 53.37× | 38.23× / 38.23× |
| fresh | `palette_64` | 10.7970 | 1.6097 | 6.71× / 6.01× | 5.04× / 5.04× |
| fresh | `palette_400` | 7.3281 | 7.4778 | 0.98× / 1.02× | 0.99× / 0.99× |
| fresh | `badges` | 0.3425 | 0.0387 | 8.84× / 9.29× | 6.84× / 6.84× |
| edit | `large` | 18.9314 | 0.1521 | 124.44× / 186.27× | 81.52× / 81.52× |

## Measurement and validation

Both sides use sasso's scoped allocator, Rust 1.100.1, release optimization, thin LTO, a single codegen unit and abort on panic. The component comparison uses the same linked executable for stock and candidate. The CPU was shared, and absolute times varied significantly. A `perf record` profile on the original `large` showed 7.49% of sampled user cycles in the hottest symbol, `eval_style_rule`. Reaching 10× on that input requires avoiding work across multiple stages.

[The harness](../../tools/runtime.py) pins processes to logical CPU 9 and alternates stock, candidate, candidate, stock. Each focused run uses five rounds. Each framework run uses three. After calibration each side independently targets 30 ms per sample, with at least one iteration. We compare median times per iteration. Linux perf counts retired user instructions in separate processes, subtracting the one-iteration count from the N+1 count and dividing by N. The ratios corroborate work reduction. Timing alone is noisy, especially close to 1×. No peak memory improvement is claimed.

[Inputs](../../tools/runtime_cases.py) include the previous 11 files, generated variants and actual edited sources. Each Rust engine matched all 42 expanded and compressed pairs against the [Dart Sass 1.104.1 digests](dart-sass-1.104.1.json). The component path also checks both edits and fresh renders on all six recipes. Both modified compilers passed 227 core unit tests each, with one ignored per build. Full sass-spec conformance, warnings, source maps and production integration remain untested.

## Reproduce

Use the Rust and Python prerequisites from [setup](../../README.md#reproduce-the-experiment) plus GNU patch. The Rust-only targets do not invoke Rattle. Pick an available CPU. Omit `RUNTIME_PERF=1` if Linux perf cannot count user instructions.

```sh
make -j3 runtime
make test-runtime test-runtime-units
RUNTIME_PERF=1 make bench-runtime BENCH_ARGS="--cpu 9 --rounds 5"
```

For live CSS verification and the framework run, install the exact packages locally.

```sh
npm install --ignore-scripts --prefix build/dart sass@1.104.1
npm install --ignore-scripts --prefix build/frameworks bootstrap@5.3.8 bulma@1.0.4 @fortawesome/fontawesome-free@6.7.2
DART_PARITY=1 make test-runtime
RUNTIME_PERF=1 make -j3 bench-frameworks BENCH_ARGS="--cpu 9 --rounds 3"
```

To repeat the untimed coverage checks and self-time sampling after the builds, use the following commands. The framework harness enables URL diagnostics, which run inside compilation. The timer is printed after any warnings. The focused in-memory harness uses default options without a URL.

```sh
python3 tools/runtime_coverage.py
python3 tools/runtime_profile.py
```

Save `build/runtime.json`, `build/frameworks.json` and `build/framework-css.json` before repeating the measurements.
