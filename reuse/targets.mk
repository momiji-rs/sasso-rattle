build/reuse-profile-src/framework.rs: build/directory-src/framework.rs tools/reuse_profile.py reuse/profile.rs partial/plan.rs
	$(PYTHON) tools/reuse_profile.py

build/reuse-profile: build/reuse-profile-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $< -o $@

build/reuse-src/framework.rs: build/directory-src/framework.rs tools/reuse_source.py reuse/last.rs
	$(PYTHON) tools/reuse_source.py

build/reuse-run: build/reuse-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O -Cpanic=abort -Ccodegen-units=1 $< -o $@

build/reuse-spec: build/reuse-src/framework.rs build/function-lib/libfunctions.rlib extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > build/reuse-src/spec.rs
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::reuse::configure(\&mode);/' extend/spec.rs >> build/reuse-src/spec.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O build/reuse-src/spec.rs -o $@

.PHONY: test-reuse-units
test-reuse-units: build/reuse-src/framework.rs build/function-lib/libfunctions.rlib partial/checks.rs intrinsic/checks.rs bindings/checks.rs
	cat $< > build/reuse-src/checks.rs
	echo 'use eval::reuse as candidate; const CANDIDATES: &[&str] = &["small","dynamic","recent","channel","all"];' >> build/reuse-src/checks.rs
	cat partial/checks.rs intrinsic/checks.rs bindings/checks.rs >> build/reuse-src/checks.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --test build/reuse-src/checks.rs -o build/test-reuse
	build/test-reuse -q

.PHONY: test-reuse-spec test-reuse bench-reuse
test-reuse-spec: build/reuse-spec build/directory-spec
	$(PYTHON) tools/reuse_spec.py
test-reuse: build/reuse-run build/directory-run build/reuse-profile build/framework-stock
	$(PYTHON) tools/reuse_bench.py
bench-reuse: build/reuse-run build/directory-run
	$(PYTHON) tools/reuse_bench.py --bench $(BENCH_ARGS)
