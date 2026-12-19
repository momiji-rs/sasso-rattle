build/early-src/framework.rs: build/reuse-src/framework.rs tools/early_source.py early/resolve.rs
	$(PYTHON) tools/early_source.py

build/early-run: build/early-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O -Cpanic=abort -Ccodegen-units=1 $< -o $@

build/early-spec: build/early-src/framework.rs build/function-lib/libfunctions.rlib extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > build/early-src/spec.rs
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::early::configure(\&mode);/' extend/spec.rs >> build/early-src/spec.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O build/early-src/spec.rs -o $@

.PHONY: test-early-units
test-early-units: build/early-src/framework.rs build/function-lib/libfunctions.rlib partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs
	cat $< > build/early-src/checks.rs
	echo 'use eval::early as candidate; const CANDIDATES: &[&str] = &["single","builtin","bound","inline","forward"];' >> build/early-src/checks.rs
	cat partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs >> build/early-src/checks.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --test build/early-src/checks.rs -o build/test-early
	build/test-early -q

.PHONY: test-early-spec test-early bench-early
test-early-spec: build/early-spec build/reuse-spec
	$(PYTHON) tools/early_spec.py
test-early: build/early-run build/reuse-run build/framework-stock build/early-spec build/reuse-spec
	$(PYTHON) tools/early_bench.py
bench-early: build/early-run build/reuse-run
	$(PYTHON) tools/early_bench.py --bench $(BENCH_ARGS)
