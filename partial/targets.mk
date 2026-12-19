build/partial-profile-src/framework.rs: build/storage-freeze-src/framework.rs tools/partial_source.py partial/loops.rs partial/profile.rs
	$(PYTHON) tools/partial_source.py profile

build/partial-profile: build/partial-profile-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $< -o $@

build/partial-src/framework.rs: build/storage-freeze-src/framework.rs tools/partial_source.py tools/storage_pairs.py partial/loops.rs partial/plan.rs
	$(PYTHON) tools/partial_source.py run

build/partial-run: build/partial-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O -Cpanic=abort -Ccodegen-units=1 $< -o $@

build/partial-spec: build/partial-src/framework.rs build/function-lib/libfunctions.rlib extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > build/partial-src/spec.rs
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::partial::configure(\&mode);/' extend/spec.rs >> build/partial-src/spec.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O build/partial-src/spec.rs -o $@

.PHONY: test-partial-units
test-partial-units: build/partial-src/framework.rs build/function-lib/libfunctions.rlib partial/checks.rs
	cat $< > build/partial-src/checks.rs
	echo 'use eval::partial as candidate; const CANDIDATES: &[&str] = &["literal", "binary", "calls", "all", "adaptive"];' >> build/partial-src/checks.rs
	cat partial/checks.rs >> build/partial-src/checks.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --test build/partial-src/checks.rs -o build/test-partial
	build/test-partial -q

.PHONY: partial test-partial test-partial-spec bench-partial process-partial
partial: build/partial-run build/storage-freeze-run build/framework-stock
test-partial: partial build/partial-profile
	$(PYTHON) tools/partial_bench.py
test-partial-spec: build/partial-spec build/recipe-spec build/storage-freeze-spec
	$(PYTHON) tools/partial_spec.py
bench-partial: partial
	$(PYTHON) tools/partial_bench.py --bench $(BENCH_ARGS)
process-partial: partial
	$(PYTHON) tools/partial_process.py $(BENCH_ARGS)

build/recipe-src/framework.rs: build/storage-freeze-src/framework.rs tools/partial_recipe.py partial/recipe.rs
	$(PYTHON) tools/partial_recipe.py

build/recipe-run: build/recipe-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O -Cpanic=abort -Ccodegen-units=1 $< -o $@

build/recipe-spec: build/recipe-src/framework.rs build/function-lib/libfunctions.rlib extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > build/recipe-src/spec.rs
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::recipe::configure(\&mode);/' extend/spec.rs >> build/recipe-src/spec.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O build/recipe-src/spec.rs -o $@

.PHONY: test-recipe-units
test-recipe-units: build/recipe-src/framework.rs build/function-lib/libfunctions.rlib partial/checks.rs
	cat $< > build/recipe-src/checks.rs
	echo 'use eval::recipe as candidate; const CANDIDATES: &[&str] = &["module", "global", "both", "reuse"];' >> build/recipe-src/checks.rs
	cat partial/checks.rs >> build/recipe-src/checks.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --test build/recipe-src/checks.rs -o build/test-recipe
	build/test-recipe -q

.PHONY: test-recipe bench-recipe process-recipe
test-recipe: partial build/partial-profile build/recipe-run
	$(PYTHON) tools/partial_residual.py
bench-recipe: partial build/recipe-run
	$(PYTHON) tools/partial_residual.py --bench $(BENCH_ARGS)
process-recipe: partial build/recipe-run
	PARTIAL_PROCESS=1 $(PYTHON) tools/partial_residual.py $(BENCH_ARGS)
