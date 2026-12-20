# sasso-rattle

[![Experimental](https://img.shields.io/badge/status-experimental-d97706)](#what-we-measured)
[![sasso 0.23.3](https://img.shields.io/badge/sasso-0.23.3-316baa)](https://github.com/momiji-rs/sasso/tree/e7d331a41739d2db008e5f58fa3f92bb03ccae2a)
[![Selector proof in AnTT](https://img.shields.io/badge/selector_proof-AnTT-26765d)](selector/specs/Lib.antt)
[![Linux x86_64](https://img.shields.io/badge/platform-Linux_x86__64-536173)](#reproduce-the-experiment)
[![MIT or Apache 2.0](https://img.shields.io/badge/license-MIT_OR_Apache--2.0-6844a4)](#license)

[繁體中文](README.zh-TW.md) · [Adaptive caching](results/adaptive/README.md) · [Color caching](results/chroma/README.md) · [Numeric loops](results/units/README.md) · [Direct comparisons](results/branch/README.md) · [Short circuits](results/truth/README.md) · [Combined evaluator](results/chains/README.md) · [Borrowed arguments](results/passargs/README.md) · [Indexed writes](results/writeidx/README.md) · [Map updates](results/callcost/README.md) · [Variable reads](results/reads/README.md) · [Borrowed selectors](results/coverage/README.md) · [Compile profile](results/profile46/README.md) · [Selector combinations](results/prune/README.md) · [Direct rule output](results/leaf/README.md) · [Utility loops](results/utility/README.md) · [String interpolation](results/splice/README.md) · [Argument handling](results/arguments/README.md) · [Selector filtering and parsing](results/finish/README.md) · [Selector sharing](results/segments/README.md) · [CPU profile after loop changes](results/profile38/README.md) · [Early loop exit](results/tailguard/README.md) · [Loop execution plans](results/scan/README.md) · [Statement fusion](results/contrast/README.md) · [Color reuse](results/shades/README.md) · [Loop invariants](results/licm/README.md) · [CPU profile](results/profile32/README.md) · [Global dependencies](results/dependencies/README.md) · [Function result cache](results/pathmemo/README.md) · [Callable plans](results/plans/README.md) · [Selector lists](results/lists/README.md) · [Updated CPU profile](results/hotspots/README.md) · [Same-unit arithmetic](results/dimensions/README.md) · [Parse-time dispatch](results/dispatch/README.md) · [Expression fusion](results/fusion/README.md) · [Qualified calls](results/early/README.md) · [Expression reuse](results/reuse/README.md) · [Runtime profile](results/audit/README.md) · [Variable lookup](results/bindings/README.md) · [Builtin intrinsics](results/intrinsic/README.md) · [Partial evaluation](results/partial/README.md) · [AST and value storage](results/storage/README.md) · [Extension indexes](results/extend/README.md) · [Selectors and output](results/output/README.md) · [Native functions](results/functions/README.md) · [Native loops](results/aot/README.md) · [Value layout](results/values/README.md) · [String templates](results/templates/README.md) · [Module exports](results/modules/README.md) · [Rule dependencies](results/rules/README.md) · [Edit latency](results/incremental/README.md) · [Built-ins and caching](results/builtins/README.md) · [Bytecode](results/vm/README.md) · [Runtime](results/runtime/README.md) · [Evaluator](results/eval/README.md) · [SCSS parser](results/parser/README.md) · [CSS numbers](results/numbers/README.md) · [Selector proof](#what-the-proof-covers) · [Benchmarks](#what-we-measured) · [Setup](#reproduce-the-experiment)

How fast is [Rattle](https://github.com/anthropics/rattle) on real Sass workloads, and what can it prove? We benchmark [sasso](https://github.com/momiji-rs/sasso) from individual compiler functions through in-memory SCSS compilation. Three machine-checked contracts cover selector classification, decimal rounding decisions and source positions.

**For compiling SCSS to CSS, use [sasso](https://github.com/momiji-rs/sasso).** This repository runs the experiments.

## Experiment 57 · When should a Sass cache grow?

Waiting for reuse before expanding a four-entry buffer kept all 183 Bootstrap hits from Pairs. On 256 distinct colors the additional bytes requested over Loops fell from **23.04% to 0.26%** with More. Supporting color and string results also enabled 53 hits in Bulma's brightness function.

The cost depends on how long a color takes to recur. Remembering 64 evicted fingerprints recovered 228 of 240 possible hits on a 16-color rotation. All adaptive builds missed every call in a 69-color rotation. Explore twelve measured sizes in the interactive report.

[Measurements and limitations](results/adaptive/README.md) · [Interactive comparison, download to open](results/adaptive/adaptive.html)

## Experiment 56 · Can a color result survive a change of helper?

Bootstrap's RFS import replaces `divide()`. Clearing stale results and rechecking dependencies enabled 238 single-color hits. Extending the cache to ordered pairs of colors saved 15,618 expression visits against Loops from experiment 55. Bootstrap used **6.725% fewer instructions** in long batches, with **1.072× and 1.062× elapsed speedups** on two CPUs.

A two-pair palette reached 9.31–9.35×. With 256 distinct colors, instruction count rose 3.165%. Bulma had no hits. Ordinary builds shifted the reported columns of two deep recursion errors. Timed builds matched Loops.

[Measurements and limitations](results/chroma/README.md) · [Interactive comparison, download to open](results/chroma/chroma.html)

## Experiment 55 · Where does division spend its time?

Joined from experiment 52 already handled 1,707 of Bootstrap's 1,766 `divide()` calls as whole numeric functions. Running 57 more loops with compatible units through native kernels removed 43,225 calls to `eval_expr`. Long batches saved **8.70% of user instructions** on both CPUs. Elapsed speedups were 1.026× and 1.004×.

Two caches raised the savings to 8.89% but added 4.59% to instruction count on 10,000 distinct inputs. Four deep recursion diagnostics moved to earlier columns in ordinary builds. Timed builds matched Joined. Neither framework reached 10× over stock sasso.

[Measurements and limitations](results/units/README.md) · [Interactive comparison, download to open](results/units/units.html)

## Experiment 54 · Can comparison plans return a boolean directly?

All 2,061 Bootstrap equality tests previously attributed to variable and template pairs compared against a quoted empty string. Recognizing that case also caught six inequality checks. The combined evaluator answered **20,001 of 22,861** binary comparisons in truth tests through shortcuts.

Returning booleans directly, looping through short circuits and recognizing empty strings together saved **1.285% of user instructions** on Bootstrap and **0.161%** on Bulma against experiment 52. Bootstrap took longer in both long runs. All four candidates matched the reference in both builds and styles on 13,841 SCSS inputs.

[Measurements and limitations](results/branch/README.md) · [Interactive comparison, download to open](results/branch/branch.html)

## Experiment 53 · Does a truth test need a Sass value?

All **6,022** observed Bootstrap short circuits can use a truth test. Following parentheses exposed 2,035 of them. Direct tests avoided 6,723 whole-value clones and 23,239 calls to the ordinary expression evaluator. The complete compile used **0.028% more instructions** than experiment 52's Joined build.

The nested condition loop saved 20.66% of instructions. Copying a left operand only when the operator returned it saved another 10.94% on a separate selection loop. Neither framework used that additional shortcut.

[Measurements and limitations](results/truth/README.md) · [Interactive comparison, download to open](results/truth/truth.html)

## Experiment 52 · Do the savings add up?

Combining map reuse and borrowed arguments cut Bulma's allocation requests by **2,590,046 bytes** per expanded compile and user instructions by **3.43%** against experiment 48. The byte savings added up exactly across eight workloads in both styles. Elapsed gains varied by CPU.

Restoring cached caller slots removed 44.7% of Bootstrap's successful local searches but saved only **0.09%** more instructions. Entering a call, binding arguments and leaving took about 2% of sampled user cycles. Expression evaluation accounted for 26%.

[Measurements and limitations](results/chains/README.md) · [Interactive comparison, download to open](results/chains/chains.html)

## Experiment 51 · Why do functions and mixins copy strings?

Only 842 of Bulma’s 17,160 direct dispatches needed full call frames. Borrowing helper arguments reduced string value clones in the two call phases from 53,198 to 17,474 and saved 1,155,926 requested bytes per compile. Reading strings directly from live modules brought the call phases to **zero string value clones** and cut full-compile instructions by **2.32%**.

Borrowing arguments alone sped up both long Bulma runs. Adding module reads produced mixed timing results. Both timed builds matched experiment 48 across 13,841 SCSS cases in both styles. The ordinary module-read build shifted stack overflow columns on four deep inputs.

[Measurements and limits](results/passargs/README.md) · [Interactive comparison to open locally](results/passargs/passargs.html)

## Experiment 50 · How fast can a local map grow?

Reusing private maps, detaching weak handles and maintaining a string index made short batches of 512 insertions **27.45–30.40× faster** than experiment 48’s `cold` compiler. For 1,024 insertions the speedup reached **48.72–56.37×**. The index alone contributed 4.67–5.19× and 9.16–9.51× respectively.

These inputs spend most of their time writing maps. Bulma never activated the index. Detaching weak handles brought builtin string clones from 44,535 down to 6,921 and cut full-compile instructions by about 2%. Bootstrap made no calls to `map.set`. Both timed variants matched the baseline across 13,841 SCSS cases in both styles. Four deep inputs shifted stack overflow columns in the ordinary indexed build.

[Measurements and limits](results/writeidx/README.md) · [Interactive comparison to open locally](results/writeidx/writeidx.html)

## Experiment 49 · Who copies Bulma’s map entries?

`map.set` accounts for 37,677 of Bulma’s 44,535 builtin string clones. Checking the local binding after evaluating all arguments allowed **1,047 of 1,509 calls** to reuse their storage. The full compile used **1.83% fewer instructions**.

A stress test inserting 512 keys ran **5.43–6.55× faster**. Bulma’s short batches were about 5% faster but long batches took 2–5% longer. Keep experiment 48’s `cold` build as the reference. Both timed variants matched its results for 13,841 SCSS cases in both output styles.

[Measurements and weak references](results/callcost/README.md) · [Interactive comparison to open locally](results/callcost/callcost.html)

## Experiment 48 · What does a variable read cost?

Of 107,434 successful read callbacks in Bootstrap, 46,069 came from numeric operations that already borrow operands. Reading the quotient directly and moving rare slash cleanup out of line saved **0.48%** of Bootstrap instructions and **0.47%** of Bulma instructions against experiment 47's combined build.

Direct string interpolation raised those savings to **0.78%** and **0.62%**, but both long Bulma batches took longer. We recommend the `cold` build for the next experiment. All three variants matched the previous build across 13,841 SCSS cases in both styles.

[Measurements and limits](results/reads/README.md) · [Interactive comparison to open locally](results/reads/reads.html)

## Experiment 47 · Borrowing selectors during comparison

Borrowing components and pseudo names reduced whole-compile allocations by **27.85%** and user instructions by **10.85–10.87%** on heavy `@extend`. The combined version used fewer cycles than experiment 45 in all 16 long-batch pairs.

Bulma saved **9.19%** of allocations and **1.94%** of instructions. Bootstrap saved **0.04%** of instructions. The component-only version matched experiment 45 across 13,841 SCSS cases. Adding borrowed names moved four stack overflow locations in ordinary builds. Timed builds matched throughout.

[Measurements and limits](results/coverage/README.md) · [Interactive comparison to open locally](results/coverage/comparison.html)

## Experiment 46 · What would it take to compile 10× faster?

Stock sasso used **2.31–2.34×** as many user cycles on Bootstrap and **4.80–5.19×** on Bulma as experiment 45. Compared with experiment 37, instructions fell **10.48%** and **7.83%** respectively. This round adds profiling tools only.

A further 10× improvement across the evaluator would bring Bootstrap to **7.59–7.72×** stock in the full-compile model. In Bulma we found 7,633 repeated specificity calculations during trimming, but all specificity work in extension accounts for only about 0.6% of compile cycles. Superselector checks account for 25,031 allocation requests.

[Measurements and limits](results/profile46/README.md) · [Interactive profile to open locally](results/profile46/model.html)

## Experiment 45 · Which selector combinations can we skip?

On the heavy `@extend` workload, 498 of 721 selector visits could use direct replacement. Together with skipping unrelated targets and streaming the remaining combinations, this reduced whole-compile allocations by **28.28%** and user instructions by **14.44%** versus experiment 44. Longer batches compiled **1.19–1.27×** as fast.

Bootstrap and Bulma each saved about 0.55% of instructions. Elapsed time varied with host load. Including earlier changes, stock sasso took **2.36–2.41×** as many user cycles on Bootstrap and **4.76–4.83×** on Bulma. Two deep nesting cases changed stack overflow locations in ordinary builds. Timed builds matched the previous experiment throughout.

[Measurements and limits](results/prune/README.md) · [Selector products](prune/paths.rs) · [Order and limit tests](prune/checks.rs)

## Experiment 44 · Can a Sass rule go straight to its destination?

Passing a completed block directly to its parent, resolving single classes and joining three strings in place saved **4.94% of allocations and 2.76% of instructions on Bootstrap** against experiment 43. Font Awesome used 10.96% fewer allocations and 7.85% fewer instructions. The 2,048-rule string control ran about twice as fast and won all 20 longer paired comparisons.

Including earlier improvements, Bootstrap compiled **2.50–2.54×** as fast as stock sasso and Bulma **4.77–5.01×**. Bulma's wall times moved in opposite directions across CPUs this round. Heavy extension showed little benefit.

[Measurements and limits](results/leaf/README.md) · [Rule handling](leaf/direct.rs) · [Grouping tests](leaf/groups.scss)

## Experiment 43 · Which parts of a Sass loop can run just once?

Bootstrap's `generate-utility` repeats the same map reads across rows. Reusing them and skipping an unchanged string update cut expression visits from **188,344 to 163,299**. Against experiment 42, expanded Bootstrap used **5.1% fewer user instructions** and ran **1.02–1.05×** as fast in the four-way comparison. Its Utilities API alone ran **1.14–1.15×** as fast.

Longer batches put Bootstrap at **2.27–2.46×** stock sasso and Bulma at **4.78–4.79×**, including earlier optimizations. Bulma and Font Awesome had no eligible loops. Font Awesome ran slower even in the longer control, so the plan remains experimental.

[Measurements and limits](results/utility/README.md) · [Loop plan](utility/plan.rs) · [Mutation control](utility/work.scss)

## Experiment 42 · Can interpolation avoid intermediate strings?

Reusing raw string values, recycling the CSS buffer and writing nested helpers into their parent reduced Bulma's allocation requests by **10.18%** and its user instructions by **2.06%** against experiment 41's positional loop. The single-string control ran **1.23×** as fast in longer batches, winning 19 of 20 passes.

Expanded Bulma ran slower on both CPUs in the first comparison. Longer batches gave mixed results. Cumulative speed against stock sasso reached **4.53–4.73× on Bulma** and **2.14–2.40× on Bootstrap**. These figures include earlier compiler changes.

[Measurements and limitations](results/splice/README.md) · [Shared strings](splice/shared.rs) · [Nested templates](splice/append.rs)

## Experiment 41 · How much work can argument handling avoid?

Over 98% of calls to the argument collector on Bootstrap and Bulma used only positional arguments. A simpler loop cut full-compile user instructions by **0.50% on Bootstrap and 0.55% on Bulma** against experiment 39. Extending a shortcut for variables and literals to every expression increased instructions in all 112 comparisons.

Recycling a small buffer removed **83.05% of Bootstrap's argument collector allocations**, or 3.72% across the compiler. Wall times varied widely under load. The positional loop alone is the better starting point for the next experiment.

[Measurements and limitations](results/arguments/README.md) · [Argument evaluator](arguments/leaves.rs) · [Buffer experiment](tools/arguments_scratch.py)

## Experiment 40 · Can the compiler skip rebuilding selectors?

The last extension filter could move or discard every selector it saw in Bootstrap and Bulma. Combining this filter with direct list construction in `selector.parse()` saved **12.18% of allocations and 3.10% of instructions** on the parse control compared with experiment 39. Even compared with the earlier owned layout, parsing used 1.86% fewer instructions.

Full compiles used just 0.13% fewer instructions on Bootstrap and 0.17% fewer on Bulma. Expanded Bootstrap ran slower on both CPUs under heavy load. Keep the new variant for selector experiments while investigating larger costs in argument evaluation.

[Measurements and limitations](results/finish/README.md) · [Extension filter](finish/filter.rs) · [Direct list construction](finish/parts.rs)

## Experiment 39 · Can completed selectors share their storage?

Sharing both levels of selector sequences with `Rc<Vec<T>>` reduced allocation requests during `@extend` by **40.34% on Bulma** and **33.04% on Bootstrap**. Compared with experiment 37, the heavy extension workload ran **1.33–1.37× faster** and won 23 of 24 timed pairs. The parse-only control made no copies and used 1.28% more instructions.

The frameworks benefited less. Full compiles used 3.55% fewer instructions on Bulma and 1.53% fewer on Bootstrap. Across all experiments, expanded CSS compilation ran **4.50–4.57×** as fast as stock sasso on Bulma and **2.18–2.19×** on Bootstrap. Wall times varied under shared host load.

[Measurements and limitations](results/segments/README.md) · [Rust implementation](segments/segment.rs) · [Selector matrix](tools/segments_maps.py)

## Experiment 38 · Where does CPU time go after the loop changes?

Bulma used **19.96% fewer user instructions** and **11.77–14.86% fewer user cycles** than experiment 30. In experiment 37, `@extend` accounts for 16.4–16.7% of Bulma's cycles, ahead of expression evaluation at 11.6–12.0%. Bootstrap still spends 28.8–29.6% on expressions.

Applying extensions and combining selectors takes **8.4% of a Bulma compile** and **5.7–5.8% of a Bootstrap compile** in user cycles. The next shared experiment should count which intermediate selectors are copied and discarded.

[Measurements and limitations](results/profile38/README.md) · [Interactive profile](results/profile38/model.html) · [Extension observers](tools/profile38_extend.py)

## Experiment 37 · When can a loop stop testing the same key?

An early exit skipped **9,180 of 9,261 iterations** in Bulma's fallback palette loop. Full compilation used **4.64% fewer instructions** than experiment 36. Switching the optimization on in one binary gave median paired speedups of **1.018–1.021×** in longer batches.

This recovered **97.53%** of the instruction savings from removing the loop by hand. A controlled input with an already present key reached 10.52–10.56× against experiment 36. The cumulative speedup for Bulma over stock sasso was 4.30–4.83×.

[Measurements and limitations](results/tailguard/README.md) · [Rust implementation](tailguard/plan.rs) · [Source-level control](tools/tailguard_control.py)

## Experiment 36 · Can a loop filter color pairs before binding locals?

Bulma could evaluate 9,122 of 9,261 pairs directly. The 7,523 that failed the threshold avoided **45,138 local writes**. With foreground color, channel and score reuse, full compilation took **11.47% fewer user instructions** than experiment 35.

Longer batches were faster in 34 of 40 pairs, with median paired speedups of **1.106× and 1.091×**. The shorter five-way comparison was slower. The cumulative speedup over stock sasso reached **4.30–4.54× on Bulma**. No loops matched in Bootstrap or Font Awesome.

[Measurements and limitations](results/scan/README.md) · [Rust plan](scan/plan.rs) · [Guard matrix](tools/scan_matrix.py)

## Experiment 35 · Can two consecutive Sass conditionals share work?

Fusing the contrast calculation with its threshold test removed **41,454 expression visits** and **9,261 scope pushes** in Bulma. Enabling it in one executable saved 2.23% of instructions. Wall ratios were 0.997× and 1.021×.

Combined with color reuse, the prototype saved **5.205% of full-compile instructions** and 4.34–4.54% of user cycles against experiment 30. Constant guard failures cost 19.13% extra instructions in a controlled loop. Stopping after one miss reduced that cost to 0.90% but missed later opportunities when inputs changed.

[Measurements and limitations](results/contrast/README.md) · [Rust plan](contrast/plan.rs) · [Guard matrix](tools/contrast_matrix.py)

## Experiment 34 · How many foreground colors does Bulma rebuild?

Bulma's 9,261 foreground HSL calls used **147 distinct inputs**. A 64-entry table served 8,834 requests. Together with channel reuse and faster access to cached function results, full-compile instructions fell **3.015%** against experiment 30 and peak RSS fell **1.76 MiB**. Wall time varied across CPUs.

A rotation of 65 colors missed every time. On Bulma, switching to LRU at the same capacity would add only eight hits.

[Measurements and limitations](results/shades/README.md) · [Interactive replay](results/shades/model.html) · [Rust implementation](shades/cache.rs)

## Experiment 33 · Can a loop reuse its first few assignments?

Reusing six statements in Bootstrap's `generate-utility` saved **14,239 expression evaluations** and **3.56% of full-compile instructions** against experiment 30. User cycles fell by 2.9–3.4% in a four-way comparison. Wall time moved in both directions across CPUs.

A stable 1,024-item loop compiled **2.73–2.84× faster**. Bulma had no eligible loops. Experiment 30 remains the framework reference.

[Measurements and limitations](results/licm/README.md) · [Loop guards](licm/plan.rs) · [Replay counts](results/licm/licm-counts.json)

## Experiment 32 · Which Sass bodies cost the most?

The interpreted bodies of Bootstrap's `generate-utility` and Bulma's `generate-color-palette` accounted for about **20% and 29% of whole-compile user cycles**. Bootstrap's `divide` accounted for a quarter of expression visits but only 5–6% of cycles in the interpreted body.

In matched runs, experiment 30 compiled Bootstrap **2.32–2.39×** and Bulma **4.24–4.33×** faster than stock sasso. Even a 10× faster evaluator would give Bootstrap about 8.3–8.4× overall in the cycle model.

[Profile and limitations](results/profile32/README.md) · [Interactive model](results/profile32/model.html) · [Named expression visits](results/profile32/profile32-owners.json)

## Experiment 31 · What if a cached function reads a global?

Checking global values before reuse sped up a repeated string loop **19.66–21.80×** against experiment 30. Updating the global every 64 calls still gave **9.01–9.64×**. With a new value on every call, pausing repeated checks reduced the instruction penalty from 27.17% to 1.93%.

Bootstrap and Bulma gained **no new cache hits**. Experiment 30 remains the framework baseline.

[Measurements and limitations](results/dependencies/README.md) · [Policy](dependencies/policy.rs) · [Invalidations and retries](results/dependencies/dependencies-counts.json)

## Experiment 30 · Can one safe branch make a function worth caching?

Bulma needed **21 executions for 1,674 string conversions**. Checking the executed path and retaining up to 32 results per closure reduced full-compile user instructions by **11.52%** against experiment 29. The two paired runs sped up 1.07–1.21×. Bootstrap rejected all 114 candidates.

Against stock sasso 0.23.3, the cumulative prototype compiled Bulma **4.07–4.45×** faster and Bootstrap **1.93–1.99×** faster. A synthetic loop rotating through 21 inputs exceeded 10× against experiment 29. A changing global made repeated checks cost 10% extra instructions.

[Measurements and limitations](results/pathmemo/README.md) · [Cache and guards](pathmemo/cache.rs) · [Hit counts](results/pathmemo/pathmemo-counts.json)

## Experiment 29 · Can repeated callable bodies skip the interpreter?

Two plans handled **1,159 template function calls and 446 map loops** in Bulma, reducing full-compile user instructions by **3.01%**. Wall ratios were 1.085× and 0.995×. Bootstrap matched neither plan and took about 3% longer in both runs.

The busiest remaining Bulma function received just **21 distinct strings across 1,674 calls**. That makes repeated conversions worth measuring next.

[Measurements and limitations](results/plans/README.md) · [Callable plans](plans/plan.rs) · [Call frequencies](results/plans/plans-counts.json)

## Experiment 28 · Which selector lists can skip parsing?

Checking multi-selector lists after a cache miss avoided **152 parses on Bootstrap** and **130 on Bulma**, matching experiment 27's prediction. Full compiles used 0.62% and 0.44% fewer user instructions with mixed elapsed times.

A focused workload with 32 unrelated selectors per list sped up **2.27–2.60×**. When the last entry of a repeated list was an extension target, checking before the cache added 6.96% more instructions. Checking after it added only 0.10%.

[Measurements and limitations](results/lists/README.md) · [List guard](lists/guard.rs) · [Decisions and allocations](results/lists/lists-counts.json)

## Experiment 27 · Where does compile time go after the evaluator changes?

From experiment 20 to 26, user instructions fell **6.30% on Bootstrap** and **7.75% on Bulma** without a consistent wall-time gain. Expressions still account for about 30% and 23% of user cycles, respectively. Style rules and `@extend` together take about a fifth of each profile.

If the whole evaluator ran 10× faster, the model estimates stock-to-candidate cycle ratios of **7.42–7.48× on Bootstrap** and **12.58–12.71× on Bulma**. Download the model and open it locally to adjust individual costs.

[Measurements and limitations](results/hotspots/README.md) · [Interactive model](results/hotspots/model.html) · [Selector decisions](results/hotspots/hotspots-selectors.json)

## Experiment 26 · Can we borrow numbers with the same unit?

Bootstrap used the same-unit shortcut 15,733 times. Reading the operands once saved **3.72%** of user instructions against experiment 25 with roughly flat elapsed time. Repeated `rem` comparisons sped up **1.49–1.60×**. Comparing `1in` with `96px` cost 16.60% more instructions.

A direct comparison with stock sasso 0.23.3 using matched flags puts cumulative wall speedups at **2.03–2.08× on Bootstrap** and **2.87–3.78× on Bulma**. Only one run of the outer-write loop crossed 10×.

[Measurements and limitations](results/dimensions/README.md) · [Arithmetic](dimensions/numbers.rs) · [Cumulative comparison](tools/dimensions_total.py)

## Experiment 25 · Can the parser choose the fast path?

Tagging expressions during parsing lets the evaluator skip impossible matches. Compared with experiment 24, direct selection saved **0.69%** of user instructions on Bootstrap and **0.11%** on Bulma. Elapsed times varied too much to establish a reliable framework speedup.

Replaying the parser inputs, including imported modules, cost 0.10% more instructions on Bootstrap and 0.06% more on Bulma. Node sizes, allocation counts and requested bytes stayed unchanged across 17 measured inputs.

[Measurements and limitations](results/dispatch/README.md) · [Parser classification](dispatch/plan.rs) · [Execution paths](dispatch/execute.rs)

## Experiment 24 · How much does skipping expression visits save?

Combining calls with their parent operators cut Bulma's evaluator visits from 407,229 to 341,989, down **16.02%**. Against experiment 23, full compilation used **2.89% fewer user instructions** and measured **1.04×** on both CPUs. Bootstrap had 10.48% fewer visits with mixed elapsed times.

With benchmark flags, both styles matched experiment 23 on 13,841 SCSS inputs. In the ordinary optimized test build, four deeply nested inputs shifted the position of a parser stack overflow even with fusion disabled.

[Measurements and limitations](results/fusion/README.md) · [Operator guards](fusion/operators.rs) · [Visit counts](results/fusion/fusion-visits.json)

## Experiment 23 · Can a qualified Sass call bind its target once?

Bulma reused **81,379 of 83,033** qualified call targets. Compared with experiment 22 it executed **3.71% fewer user instructions**. Full compilation measured 1.07× and 0.98× by elapsed time, leaving the time benefit uncertain. Neither Bootstrap nor Font Awesome reached this path.

A focused loop calling a builtin re-exported through `@forward` sped up **1.79–1.86×**. Six modes matched experiment 22 on 13,841 SCSS inputs in both styles.

[Measurements and limitations](results/early/README.md) · [Guarded resolver](early/resolve.rs) · [Namespace tests](early/checks.rs)

## Experiment 22 · When does repeating an expression pay off?

Caching the last result of selected map and color operations reduced full-compile user instructions by **0.83% on Bootstrap** and **1.34% on Bulma** against experiment 20. In the same executable, switching the caches on gave 1.00× and 1.06–1.07× elapsed speedups respectively.

Keeping eight variable keys raised Bulma’s eligible `map.get` hit rate from **21.4% to 96.2%**. It saved only another 0.06 percentage points of instructions. Rotating through nine keys missed every time and added 7.40% on that stress case.

[Measurements and checks](results/reuse/README.md) · [Expression observer](reuse/profile.rs) · [Site-local caches](reuse/last.rs)

## Experiment 21 · Can runtime work alone deliver 10×?

Full expanded compilation in experiment 20 was **1.89–1.93× faster on Bootstrap** and **3.04–3.31× faster on Bulma** by elapsed time against stock sasso. Font Awesome had mixed results. The synthetic outer-write loop was the only case near 10× by CPU cycles.

Expression evaluation still accounts for 32% of Bootstrap and 27% of Bulma user cycles. Even a hypothetical 10× speedup across the evaluator and selectors would put Bootstrap at **7.83–8.17×** stock by cycles. The same model puts Bulma at **11.87–13.09×**.

[Measurements and limits](results/audit/README.md) · [Offline interactive model](results/audit/model.html) · [Stack sampler](tools/audit_stacks.py)

## Experiment 20 · How far does a variable read have to search?

Recording local variable locations at binding time and sharing them across reads and writes saved **7.38% of Bootstrap's user instructions and 5.17% of Bulma's** against experiment 19. Full in-process compilation measured **1.03–1.04×** across those frameworks.

In a loop reading and updating outer locals, eight extra nested blocks measured **2.43–2.64×** and 128 blocks measured **16.30–16.68×**. Bootstrap's longest observed scope chain had nine frames and Bulma's had seven. All nine modes preserved CSS and success status on 13,841 SCSS inputs. Four deep cases changed stack overflow positions.

[Measurements and checks](results/bindings/README.md) · [Per-site resolver](bindings/resolve.rs) · [Shared locations](bindings/directory.rs)

## Experiment 19 · How much work can a builtin call skip?

Direct paths for numeric HSL, division and key positions helped Bulma execute **8.43% fewer instructions** than in experiment 18. Peak RSS fell from about **52.9 to 46.8 MiB**. With two compiles per process, Bulma measured **1.08–1.10×** by CPU time and Bootstrap was nearly unchanged.

On a 1,024-entry map with changing keys, skipping the intermediate list in `list.index(map.keys($table), $key)` and building a position index on demand sped up full in-process compilation **27.91–27.98×**. A separate `map.get()` test measured **7.30–7.39×**. Neither framework used the new index.

[Measurements and checks](results/intrinsic/README.md) · [Builtin paths](intrinsic/ops.rs) · [Position index](intrinsic/positions.rs)

## Experiment 18 · Which parts of a loop stay constant?

Reading the last key of a 1,024-entry map 2,048 times sped up in-process compilation **12.03–13.68×** with result reuse. Rotating keys erased the gain. Neither Bootstrap nor Bulma hit that cache.

Compared with experiment 17's `freeze` build, caching whole expressions added 3.17% and 3.91% of user instructions on Bootstrap and Bulma. Preparing fixed builtin arguments while rereading variables saved **6.51% and 3.36%** respectively. The second run showed virtually unchanged in-process times for both frameworks. CSS and success status matched on 13,841 SCSS inputs, with four deep-nesting cases changing stack overflow positions.

[Measurements and checks](results/partial/README.md) · [Expression reuse](partial/plan.rs) · [Fixed arguments](partial/recipe.rs)

## Experiment 17 · What does copying Sass values cost?

On Bulma, 429,320 calls to `Value::clone` requested only **7,732 bytes**. Sharing constant lists and maps at their AST nodes reduced full-compile instructions by **2.08%** on Bulma and sped up a generated loop **5.42–5.72×**. Making just the last element dynamic erased that speedup.

Shrinking `Value` from 40 to 32 bytes, combining sibling operands and reusing collections and unit handles lowered Bulma's peak RSS from about **54.3 to 50.1 MiB**. Framework timings were mixed. Across 13,841 pinned SCSS inputs, CSS and success status were unchanged. Four deeply nested cases changed stack overflow diagnostics.

[Measurements and differing diagnostics](results/storage/README.md) · [Collection reuse](storage/freeze.rs) · [Unit handles](storage/pool.rs)

## Experiment 16 · How does registration order affect `@extend`?

With 1,024 independent registrations **before** their target rules, looking up each class's registry range sped up in-process compilation **28.01–30.55×** over the same engine with that lookup disabled. Starting a new process each time, the optimized compiler measured **15.10–16.12×** against stock sasso on this generated input. When rules came first, a separate ordered batch index and dependency checks helped instead.

Bootstrap and Bulma never used the registry shortcut. The batch index, dependency checks and result sharing together saved **4.89% and 2.59%** of full-compile instructions against the experiment 15 configuration. Eight modes agreed on 389 selected sass-spec cases in both output styles.

[Measurements and checks](results/extend/README.md) · [Batch scheduling and reuse](extend/index.rs) · [Registry lookup](extend/direct.rs)

## Experiment 15 · Which selectors can skip `@extend`?

Filtering unrelated selectors and specializing a single-declaration mixin cut retired user instructions by **14.55% on Bootstrap** and **8.65% on Bulma** in the same executable. Bootstrap peak RSS fell from 38.4 MiB in experiment 14 to about **28.2 MiB**. A separate experiment with buffering adjacent declarations added instructions on most workloads.

With one fresh process per compile, all previous optimizations plus the filter and mixin plan measured **1.45–1.52× on Bootstrap** and **2.26–2.40× on Bulma** against stock sasso. Font Awesome and the generated large input showed no reliable gain.

[Phase timings and CSS checks](results/output/README.md) · [Selector filter](output/selector.rs) · [Mixins and declaration output](output/path.rs)

## Experiment 14 · How much does the rest of the function cost?

With native loops already enabled, compiling the surrounding SassScript function covered **1,707 of 1,766** Bootstrap `divide()` calls. Directly reading simple arguments as well cut retired user instructions by **8.17%** across the full Bootstrap compile. The two runs measured **1.11–1.18×** in a running process and **1.04–1.09×** with a new process each time.

Bulma saved about 0.5% of instructions because earlier caching already removed most repeated work. A control that computed a weighted sum for 1,024 distinct colors saved about 46%.

[Measurements and checks](results/functions/README.md) · [Function analysis](functions/specialize.rs) · [Generated Rust](results/functions/functions.rs)

## Experiment 13 · Compiling SassScript loops to native code

Compiling numeric `@while` loops to Rust made a deliberately loop-heavy compilation **12.97–13.00× faster** than the register VM in a running process. Bootstrap improved **1.03–1.06×**. Just reusing its two loop plans saved 2.81% of user instructions. Native execution saved another 3.09% relative to reuse. Bulma reached no eligible loops.

Including a fresh process per compilation reduced the long series gain to **1.51–1.72×**. Bootstrap showed no consistent speedup in this setup. The three kernels are built in advance. Generating and compiling them during a single Sass request would cost more than the time saved.

[Timings and build costs](results/aot/README.md) · [Generator](tools/aot_generate.py) · [Generated Rust](results/aot/kernels.rs)

## Experiment 12 · What does a 40-byte Sass value save?

Reducing Rust’s `Value` from 64 to 40 bytes lowered peak RSS for Bulma from **72.1 to 63.1 MiB** versus experiment 11. The smaller layout saved 1.05% of user instructions. Direct evaluation of simple unitless arithmetic saved another 2.53%. The arithmetic check slowed one large input with no eligible expressions by about 4.5%.

Across two fresh-process runs, the accumulated optimizations compiled Bulma **2.29–2.61× faster** than stock sasso. A separate numeric test found 27 modulo differences with Dart Sass. An untimed correction matched all 2,560 expressions in that test.

[Timings and memory](results/values/README.md) · [Layouts](values/targets.mk) · [Arithmetic](values/numeric.rs) · [Modulo differences](results/values/value-matrix.json)

## Experiment 11 · How fast is a single compile in a fresh process?

Bulma 1.0.4 took **89.60–93.29 ms** in the new build against **180.30–198.01 ms** in stock sasso across two runs. The new build combines experiment 07 with a string template optimizer. The optimizer alone reduced user instructions by 17.52% relative to experiment 07 and made the fresh process 1.19–1.23× faster.

Every measured process started from source. No compiler state crossed runs. Bulma combined 11,854 pairs of calls into a single string builder. Bootstrap and Font Awesome never used that path. A separate test of forced inlining added instructions.

[Measurements and limits](results/templates/README.md) · [Template plan](templates/plan.rs) · [Fresh-process harness](tools/template_process.py)

## Experiment 10 · Can we change module bindings without reloading the framework?

Changing a Bulma color binding used by 100 of 10,000 generated rules fell from **73.99–77.46 ms to 1.11–1.30 ms** across two runs. That is **59–67× faster** than the warm session from experiment 09. Changing a Bootstrap color binding was 37–43× faster. A function argument affecting all 10,000 rules improved 6.3–6.8×.

The Rust session stores public scalar values and replays eligible functions on fresh arguments. A change to the framework files still rebuilds the library. Initial builds and ordinary local edits showed no consistent speedup.

[Measurements and limits](results/modules/README.md) · [Export capture](modules/exports.rs) · [Rebinding](modules/snapshot.rs) · [Checks](tools/module_bench.py)

## Experiment 09 · How many rules does one edit invalidate?

With Bulma 1.0.4 and 10,000 generated application rules, changing a margin variable used by 100 rules was **51.05–72.21× faster** than full compilation in the same Rust engine. Changing a spacing value used by all 10,000 was **5.05–5.93× faster**. Both measurements use a warm session.

Switching 100 rules from blue to red took **1.57–2.11 ms** when both colors were already loaded. Editing the module binding took **83.89–99.49 ms** because the session reevaluated Bulma. Both changes produced identical CSS in each output style. The first build used about 12% more instructions to populate the cache. The prototype supports a restricted set of one-line definitions and flat rules.

[Measurements and limits](results/rules/README.md) · [Dependency analysis](rules/plan.rs) · [Session](rules/session.rs) · [Checks](tools/rule_bench.py)

## Experiment 08 · How fast can an edit be?

A session can reuse CSS from one unchanged, namespaced `@use` when the following application rules are independent. With Bulma and 4,000 generated rules, changing a spacing variable used by every rule took **6.44–7.46 ms** versus **67.80–87.75 ms** for full compilation. That is a **10.54–11.76×** speedup. At 10,000 rules a single run measured 3.95×.

This is a CSS-only edit experiment. The first build still evaluates the framework. The session rechecks import resolutions and file contents on every edit. A dependency change, a reference to a module member or `@extend` triggers full evaluation. A separate extension to scalar function caching helped a repeated numeric workload but showed little benefit on the frameworks.

[Results and limits](results/incremental/README.md) · [Session](incremental/edit.rs) · [Scalar keys](incremental/scalars.rs) · [Dependency tests](tools/edit_files.py)

## Experiment 07 · Which calls can we skip?

Bulma computed luminance 10,055 times for just 221 distinct color inputs. A bounded cache for eligible Sass functions reused **97.8%** of those results. Caching alone made full compilation 1.74–1.75× faster across two runs.

Combining the cache, six specialized built-in calls and the previous loop VM cut retired instructions by **52.3% on Bulma** and **34.6% on Bootstrap**. Peak process memory dropped 30.1% on Bulma and rose 6.3% on Bootstrap. Font Awesome timings showed no consistent improvement. These Rust prototypes run on disposable copies of sasso.

[Timings, memory and controls](results/builtins/README.md) · [Eligibility and cache](builtins/memo.rs) · [Direct dispatch](builtins/direct.rs)

## Experiment 06 · How much SassScript should run as bytecode?

Compiling whole numeric `@while` loops into a small register VM made Bootstrap 5.3.8 **1.39–1.42× faster** across two runs. The first run cut full compilation from 44.87 ms to 32.25 ms. Bulma never entered that path. Font Awesome spent little time there.

The other Rust prototypes explain why the boundary matters. More than 90% of variable reads in Bootstrap and Bulma hit cached local slots. An expression VM handled 67% of Bootstrap's expression nodes, yet the combination took 4% longer than stock on that workload. Only the loop VM kept the intermediate numbers in registers across iterations.

[Timings, coverage and reproduction](results/vm/README.md) · [Local slots](vm/slots.rs) · [Expression VM](vm/tape.rs) · [Loop VM](vm/registers.rs)

## Experiment 05 · Where can we get 10×?

Three **Rust** prototypes isolate the cost of repeated work. A lazy string index made 8,192 map probes **34–37×** faster over an entire compilation. Specializing a narrow integer loop made the scope workload **12–15×** faster. A separate generator for independent components reached **22–26×** on 400 rows sharing 16 colors, with a fresh cache each time. With 400 different colors its advantage disappeared.

The compiler patches showed no comparable gain on Bootstrap, Bulma or Font Awesome. The component generator requires a trusted recipe and only targets CSS. All three remain experiments in this repository.

[Framework results, controls and reproduction](results/runtime/README.md) · [Map patch](runtime/map-index.patch) · [Numeric specialization](runtime/reduction.rs) · [Component generator](runtime/components.rs)

## Experiment 04 · SassScript evaluation and compilation

Rattle reduced evaluation time by **18%** on the variable scope workload and **32%** on heavy selector extension. For full compilation against Rust with sasso’s CLI allocator, those gains were **19–20%** and **7–8%**. User-defined functions took **13–22% longer** to compile. These results favor retaining the Rust compiler and profiling specific hot paths.

The evaluator and compiler paths matched Dart Sass 1.104.1 on **11 inputs in expanded and compressed CSS**. The benchmark builds a limited port for self-contained files. It excludes host callbacks and uses concrete module and callable references. These are differential checks. No proof establishes SassScript semantics.

[Results and limitations](results/eval/README.md) · [Benchmark driver](tools/eval_driver.rs) · [Focused workloads](evalbench/cases)

## Experiment 03 · SCSS parser

Rattle took less time on eight of nine files with both toolchains’ default allocators. Against **Rust with sasso’s CLI allocator**, Rattle took less time on three. It cut parse time by **25–26%** for a large map, used **25% more resident memory** per additional live tree for that input, and took **32–35% longer** for selector lists. All four builds agreed on 272 AST dumps and 272 parser errors. The proof covers one source position update.

[Timing and memory](results/parser/README.md) · [Cursor contract](cursor/src/lib.rt) · [AnTT specification](cursor/specs/Lib.antt)

## Experiment 02 · CSS numbers

Does Ryū’s advantage survive Sass rounding and unit output? On the same fractional inputs, Rattle spent **7.8–7.9% less time** on the 400-component stylesheet and **15.7–17.1% less** on seven smaller workloads. This compares the expanded number writer, including the unit, in isolated replays.

[Read the measurements](results/numbers/README.md) · [Rounding contract](rounding/src/lib.rt) · [AnTT proof](rounding/proofs/Lib.antt)

The rounding proof covers the decision to keep, truncate or round up based on the eleventh fractional digit. Changing `>=` to `>` fails the proof for the digit `5`. The proof stops before carry propagation. The numeric suite checks 184,666 outputs across both Rattle builds, both CSS styles and the raw Ryū control.

## What the proof covers

The [scanner](selector/src/lib.rt) answers two questions in one pass. Does the selector fit a restricted ASCII grammar? If so, does it contain a percent sign?

| Input | Result | Meaning |
|---|---|---|
| `.btn:hover` | `Some(false)` | Accepted, no percent sign |
| `%base .item` | `Some(true)` | Accepted, percent sign present |
| `a > b` or `a  b` | `None` | Defer to the full normalizer |

The [AnTT specification](selector/specs/Lib.antt) defines the answer recursively over bytes. The [loop invariant](selector/proofs/Invariants.antt) says that processing the remaining bytes from the current state must give the same answer as processing the whole input from the start. Running `make mutation` deliberately breaks percent tracking in a temporary copy and checks that the proof fails.

Under [Rattle’s assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md), the scanner terminates, avoids panics and meets that specification. Resource exhaustion can still abort execution. Whether the full normalizer preserves every accepted selector remains an open proof obligation. The other functions have differential tests. No proof establishes Dart Sass compatibility.

## What we measured

In **experiment 01**, both runs passed **289,575 item comparisons** against Rust sasso, including boundary cases. The count includes testing both scanners on the same inputs. For timing, we replayed calls from a 400-component stylesheet (`large`) and seven single-file compiler workloads (`gate`).

Each cell shows the change in median elapsed time for Rattle relative to Rust across two runs. **Negative means less time.**

| Function | large A | large B | gate A | gate B |
|---|---:|---:|---:|---:|
| Selector check, shared source | +7.8% | +4.8% | +9.8% | +8.8% |
| Selector check, proved implementation | +27.6% | +3.8% | +3.6% | +2.9% |
| Unquoted CSS strings | −44.3% | −44.3% | −38.9% | −38.9% |
| Source map VLQ encoding | −4.2% | +0.5% | +1.4% | +1.9% |
| Ryū float formatting | −10.8% | −11.5% | −13.2% | −13.5% |

Ryū saved the most time in absolute terms. In run B, formatting 13,007 numbers from `large` took 382 µs in Rust and 338 µs in Rattle. The larger percentage gain on strings saved just 4 µs and covered only three distinct strings. Selector timings varied substantially in run A. The two scanners use different algorithms, so their timings cannot isolate the cost of verification.

[Run A](results/2026-12-18-a.json) and [run B](results/2026-12-18-b.json) include the raw samples, toolchain revisions and host details. These measurements cover individual functions. They exclude the full Sass evaluator, file I/O and overall compilation time.

## Reproduce the experiment

Use x86-64 Linux with AVX2, Git, GNU Make 4.3+, Python 3.12+, rustup, and Bazel 9.3.1. The recorded runs used Rust 1.100.1 and Rattle [`3237c1496`](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56). Rattle is a research preview. Use trusted inputs and build tools.

From an empty directory, keep the relative paths shown below so Bazel can find the local Rattle module.

```sh
git clone https://github.com/anthropics/rattle.git rattle
git -C rattle checkout --detach 3237c1496bb7566637d2bacf51c67d8c984d4e56
git clone https://github.com/momiji-rs/sasso.git momiji-rs/sasso
git clone https://github.com/momiji-rs/sasso-rattle.git momiji-rs/sasso-rattle
```

Follow [Rattle’s bootstrap instructions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source) to produce `rattle/rattle/build/rattle`. Allow several hours for a first bootstrap. If Bazel is on your PATH, use the following commands. If the executable is already at `rattle/rattle/build/bazel`, omit the export.

```sh
cd momiji-rs/sasso-rattle
export BAZEL="$(command -v bazel)"
make test
```

| Command | What it does |
|---|---|
| `make proof` | Check selector, rounding and cursor proofs without collecting traces. |
| `make mutation` | Check all three original proofs, then require each deliberately broken copy to fail. |
| `make test` | Check 474,241 replays, 1,632 parser results and 132 CSS comparisons, including saved Dart Sass digests. |
| `make bench` | Check and time experiment 01, writing `build/results.json`. |
| `make bench-numbers` | Check and time experiment 02, writing `build/numbers.json`. |
| `make bench-parser` | Check and time experiment 03, including resident memory, writing `build/parser.json`. |
| `make bench-eval` | Compare evaluation and full in-memory compilation on 11 inputs, writing `build/eval.json`. |
| `make parity-eval` | Compare CSS with [a live Dart Sass installation](results/eval/README.md#reproduce). |
| `make test-runtime test-runtime-units` | Check the separate Rust prototypes and their upstream core unit tests. Requires GNU patch. |
| `make bench-runtime` | Run the focused Rust comparisons, writing `build/runtime.json`. |
| `make bench-frameworks` | Measure three [pinned npm projects](results/runtime/README.md#reproduce) with file imports. |
| `make test-vm test-vm-units` | After [setup](results/vm/README.md#reproduce), check four variants against stock, Dart Sass and the upstream core tests. |
| `make bench-vm` | Compare slots and two bytecode strategies. Set `VM_CONFIRM=1` to include the combined variant on the framework and series workloads. |
| `make test-builtins test-builtins-units` | After [setup](results/builtins/README.md#reproduce), compare CSS and diagnostics and run upstream unit tests. |
| `make bench-builtins` | Compare dispatch, within-compile caching and the combined compiler. Set `CALL_CONFIRM=1` for the shorter reverse-order run. |
| `make test-edits test-edits-units` | After [setup](results/incremental/README.md#reproduce), check edit and revert sequences, dependency invalidation and upstream units. |
| `make bench-edits` | Measure first builds, changed applications and scalar memoization. See the report for the rule-count sweep. |
| `make test-rules test-rules-units` | After [setup](results/rules/README.md#reproduce), check CSS, invalidation counts and compiler units. |
| `make bench-rules` | Measure sparse and broad edits, module reloads and the first build. |
| `make test-modules test-modules-units` | After [setup](results/modules/README.md#reproduce), check module exports, dependency invalidation and compiler units. |
| `make bench-modules` | Compare binding edits, new function arguments and initial session cost. |
| `make test-templates test-templates-units` | After [setup](results/templates/README.md#validation-and-reproduction), check template evaluation, counters and compiler units. |
| `make bench-templates` | Compare full compiles in memory. Use the [process harness](tools/template_process.py) for one compile per process. |
| `make test-values test-values-units test-value-matrix` | After [setup](results/values/README.md#reproduce), check compact layouts, unit tests and the separate modulo correction. |
| `make bench-values` | Compare full compilations across three layouts and the numeric optimization. |
| `make test-aot test-aot-units` | After [setup](results/aot/README.md#reproduce), check all four modes and the loop budget. |
| `make bench-aot` | Compare tree evaluation, VM lowering, plan reuse and native loops, including fresh processes. |
| `make test-functions test-functions-units` | After [setup](results/functions/README.md#reproduce), verify specialized functions and fallbacks. |
| `make bench-functions` | Compare native functions and direct argument reads against the existing native loops. |
| `make test-output test-output-units` | After [setup](results/output/README.md#reproduce), check all six output modes and run unit tests. |
| `make profile-output`, `make bench-output` | Time individual stages and compare selector filtering, mixin plans and declaration buffering. |
| `make test-extend test-extend-units test-extend-spec` | After [setup](results/extend/README.md#reproduce), check both drivers, unit tests and the pinned SCSS subset. |
| `make profile-extend`, `make bench-extend`, `make bench-extend-direct` | Profile extension work and compare the two registration orders. |
| `make test-storage test-storage-spec` | After [setup](results/storage/README.md#reproduce), check eight executables and compare UTF-8 SCSS entries from sass-spec. |
| `make profile-storage`, `make bench-storage`, `make bench-storage-follow` | Count allocator traffic and measure AST and value representations. |
| `make test-recipe`, `make test-partial-spec`, `make bench-partial`, `make bench-recipe` | Check both partial evaluation strategies and measure expression reuse and builtin specialization. |
| `make test-positions`, `make test-intrinsic-spec`, `make bench-intrinsic`, `make bench-positions`, `make cpu-intrinsic` | Check builtin shortcuts and key positions, then measure compilation and process CPU time. |
| `make test-directory`, `make test-bindings-spec`, `make bench-bindings`, `make bench-directory`, `make bench-binding-depth` | Compare variable lookup strategies and measure the effect of scope depth. |
| `make test-audit`, `python3 tools/audit_model.py --source results/audit --check` | Verify the profiling builds and replay the published speedup model. |
| `make test-reuse`, `make test-reuse-spec`, `make bench-reuse` | Check expression reuse and compare one cached key with eight. |
| `make test-early`, `make test-early-spec`, `make bench-early` | Verify guarded module targets and time repeated qualified calls. |
| `make test-fusion-visits`, `make test-fusion-spec`, `make test-fusion-timed-spec`, `make bench-fusion` | Compare evaluator visits, diagnostics and compile times across six expression shortcuts. |
| `make test-dispatch`, `make test-dispatch-spec`, `make test-dispatch-timed-spec`, `make bench-dispatch` | Check parser classifications and measure allocations, parsing and full compiles. |
| `make test-dimensions`, `make test-dimensions-spec`, `make test-dimensions-timed-spec`, `make bench-dimensions`, `make bench-dimensions-total` | Verify unit handling and compare against experiment 25 and stock sasso. |
| `make test-hotspots`, `make test-hotspots-selectors`, `make bench-hotspots` | Remeasure six full compiles and attribute CPU cycles, instructions and allocations by phase. |
| `make test-lists`, `make test-lists-spec`, `make test-lists-timed-spec`, `make bench-lists` | Check selector lists, source maps and the cost of testing before or after cache lookup. |
| `make test-plans`, `make test-plans-units`, `make test-plans-spec`, `make test-plans-timed-spec`, `make bench-plans` | Check function and mixin plans and measure their separate costs |
| `make test-pathmemo`, `make test-pathmemo-units`, `make test-pathmemo-spec`, `make test-pathmemo-timed-spec`, `make bench-pathmemo`, `make bench-pathmemo-stock` | Check result reuse and compare against experiment 29 and stock sasso |
| `make test-dependencies`, `make test-dependencies-units`, `make test-dependencies-spec`, `make test-dependencies-timed-spec`, `make bench-dependencies` | Compare lexical dependency checks and adaptive backoff |
| `make test-profile32`, `make test-profile32-owners`, `make bench-profile32`, `make bench-profile32-focus` | Compare experiments 26 and 30 with stock sasso and sample selected Sass bodies |
| `make test-licm`, `make test-licm-units`, `make test-licm-spec`, `make test-licm-timed-spec`, `make bench-licm`, `make bench-licm-cycles` | Check and time reuse of loop-invariant assignments |
| `make test-shades`, `make test-shades-units`, `make test-shades-spec`, `make test-shades-timed-spec`, `make test-shades-trace`, `make bench-shades`, `make bench-shades-cycles`, `make bench-shades-memory` | Check color reuse, record HSL input order and measure full compiles |
| `make test-contrast`, `make test-contrast-units`, `make test-contrast-spec`, `make test-contrast-timed-spec`, `make test-contrast-matrix`, `make test-contrast-stop`, `make bench-contrast`, `make bench-contrast-cycles`, `make bench-contrast-memory`, `make bench-contrast-stop` | Check statement fusion and compare fallback policies |
| `make test-scan`, `make test-scan-units`, `make test-scan-spec`, `make test-scan-timed-spec`, `make test-scan-matrix`, `make bench-scan`, `make bench-scan-cycles`, `make bench-scan-memory`, `make bench-scan-styles` | Check map loops and measure deferred writes and foreground reuse |
| `make test-tailguard`, `make test-tailguard-units`, `make test-tailguard-spec`, `make test-tailguard-timed-spec`, `make bench-tailguard`, `make bench-tailguard-cycles`, `make bench-tailguard-control` | Check early loop exit and compare with removing the loop by hand |
| `make test-profile38`, `make bench-profile38`, `make bench-profile38-focus`, `make bench-profile38-extend` | Compare experiments 30 and 37 and profile Sass calls and extension work |
| `make test-segments`, `make test-segments-units`, `make test-segments-spec`, `make test-segments-timed-spec`, `make test-segments-maps`, `make bench-segments`, `make bench-segments-pairs`, `make bench-segments-stock`, `make bench-segments-memory` | Compare four selector storage layouts, check output and source maps, and measure time and memory |
| `make test-finish`, `make test-finish-units`, `make test-finish-spec`, `make test-finish-timed-spec`, `make test-finish-maps`, `make bench-finish` | Measure selector filtering and list construction and check output and source maps |
| `make test-arguments`, `make test-arguments-units`, `make test-arguments-spec`, `make test-arguments-timed-spec`, `make test-arguments-maps`, `make bench-arguments`, `make bench-arguments-scratch` | Measure argument collection, expression evaluation and buffer recycling and check CSS, diagnostics and source maps |
| `make test-splice`, `make test-splice-units`, `make test-splice-spec`, `make test-splice-timed-spec`, `make test-splice-maps`, `make bench-splice`, `make bench-splice-stock`, `make bench-splice-memory` | Measure interpolation, buffer reuse and nested template writes across full compiles |
| `make test-utility`, `make test-utility-units`, `make test-utility-spec`, `make test-utility-timed-spec`, `make test-utility-maps`, `make bench-utility`, `make bench-utility-stock`, `make bench-utility-memory`, `make bench-utility-control` | Compare loop reuse, mutation fallback and repeated reference runs on complete compiles |
| `make test-leaf`, `make test-leaf-units`, `make test-leaf-spec`, `make test-leaf-timed-spec`, `make test-leaf-maps`, `make bench-leaf`, `make bench-leaf-stock`, `make bench-leaf-memory` | Measure class resolution, direct rule output and interpolation across complete compiles |
| `make test-prune`, `make test-prune-units`, `make test-prune-spec`, `make test-prune-timed-spec`, `make test-prune-maps`, `make bench-prune`, `make bench-prune-stock`, `make bench-prune-memory` | Measure target rejection, direct replacements and streamed selector combinations |
| `make test-profile46`, `make test-profile46-trim`, `make bench-profile46`, `make bench-profile46-focus`, `make bench-profile46-extend` | Compare phases, Sass calls, allocation requests and selector trimming across experiments 37 and 45 |
| `make test-coverage`, `make test-coverage-units`, `make test-coverage-spec`, `make test-coverage-timed-spec`, `make test-coverage-maps`, `make bench-coverage` | Measure component and pseudo name borrowing in full compiles |
| `make test-reads`, `make test-reads-units`, `make test-reads-spec`, `make test-reads-timed-spec`, `make test-reads-maps`, `make test-reads-sharing`, `make test-reads-phases`, `make bench-reads` | Measure variable reads, Value clones, slash handling and interpolation |
| `make test-callcost`, `make test-callcost-units`, `make test-callcost-spec`, `make test-callcost-timed-spec`, `make test-callcost-maps`, `make test-callcost-owners`, `make test-callcost-detach`, `make bench-callcost` | Trace builtin clones and compare moving arguments with reusing local maps. |
| `make test-writeidx`, `make test-writeidx-units`, `make test-writeidx-spec`, `make test-writeidx-timed-spec`, `make test-writeidx-maps`, `make test-writeidx-sequences`, `make bench-writeidx` | Measure weak handle detachment and indexed writes across map sizes. |
| `make test-passargs`, `make test-passargs-units`, `make test-passargs-spec`, `make test-passargs-timed-spec`, `make test-passargs-maps`, `make bench-passargs` | Trace call frames and value clones, then measure borrowed arguments and module string reads. |
| `make test-chains`, `make test-chains-units`, `make test-chains-spec`, `make test-chains-timed-spec`, `make test-chains-maps`, `make test-chains-stress`, `make profile-chains`, `make bench-chains` | Combine map reuse and borrowed arguments, check nested calls and profile scope changes. |
| `make test-truth`, `make test-truth-units`, `make test-truth-spec`, `make test-truth-timed-spec`, `make test-truth-maps`, `make test-truth-matrix`, `make test-truth-plans`, `make bench-truth` | Test short circuits, grouped conditions and selective copying, then compare branch counts and full compiles. |
| `make test-branch`, `make test-branch-units`, `make test-branch-spec`, `make test-branch-timed-spec`, `make test-branch-maps`, `make test-branch-matrix`, `make test-branch-inspect`, `make test-branch-fallback`, `make bench-branch` | Compare direct boolean results, short-circuit jumps and empty strings. Inspect remaining operands. |
| `make test-units`, `make test-units-rust`, `make test-units-spec`, `make test-units-timed-spec`, `make test-units-maps`, `make test-units-matrix`, `make test-units-colors`, `make bench-units` | Test numeric loops with units, compare two caches and count repeated color arguments. |
| `make test-chroma`, `make test-chroma-rust`, `make test-chroma-spec`, `make test-chroma-timed-spec`, `make test-chroma-maps`, `make test-chroma-matrix`, `make test-chroma-traffic`, `make bench-chroma` | Measure color reuse, invalidation after a binding change and allocation overhead. |
| `make test-adaptive`, `make test-adaptive-rust`, `make test-adaptive-spec`, `make test-adaptive-timed-spec`, `make test-adaptive-maps`, `make test-adaptive-matrix`, `make test-adaptive-traffic`, `make bench-adaptive` | Compare delayed table growth, rotating palettes and reuse of color and string results. |
| `make profile-parser` | Measure three fresh Rattle application builds, writing `build/parser-profile.json`. |
| `make layout` | Compare isolated AST type sizes in bytes. Heap storage is excluded. |
| `make clean` | Remove generated sources and local results, keeping the Bazel cache. |

[The capture script](tools/prepare.py) reads a Git archive of [sasso 0.23.3](https://github.com/momiji-rs/sasso/commit/e7d331a41739d2db008e5f58fa3f92bb03ccae2a). It instruments a temporary copy and compiles the inputs with expanded CSS, source maps and sasso’s scoped allocator. Local edits in the sasso checkout stay untouched. Set `SASSO_DIR` to use another checkout containing the pinned commit.

[The replay driver](replay/src/main.rs) uses uninstrumented functions. Rust uses `-O`, thin LTO and one codegen unit. Rattle uses O3 with proofs enabled. Each process warms up once and reuses its output buffer. [The benchmark](tools/run.py) alternates Rust, Rattle, Rattle, Rust on one CPU. The experiment 01 runs used `make bench BENCH_ARGS="--cpu 4 --rounds 6"`, yielding 12 samples per implementation per row. The default chooses the first available CPU and runs four rounds.

## License

Available under [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE), at your option. Rattle is built separately from its own repository.
