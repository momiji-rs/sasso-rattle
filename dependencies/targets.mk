build/dependencies-src/framework.rs: build/pathmemo-src/framework.rs tools/dependencies_source.py dependencies/policy.rs
	$(PYTHON) tools/dependencies_source.py

build/dependencies-profile: build/dependencies-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort --cfg after_cache --cfg path_counts $< -o $@

build/dependencies-run: build/dependencies-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache $< -o $@

build/dependencies-src/spec.rs: build/dependencies-src/framework.rs extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > $@
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::fusion::configure("all"); eval::plans::configure("all"); eval::pathmemo::configure("bounded"); eval::pathmemo::policy(\&mode);/' extend/spec.rs >> $@
build/dependencies-spec: build/dependencies-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O --cfg after_cache $< -o $@
build/dependencies-timed: build/dependencies-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache $< -o $@

.PHONY: test-dependencies-spec test-dependencies-timed-spec test-dependencies bench-dependencies
test-dependencies-spec: build/pathmemo-spec build/dependencies-spec
	$(PYTHON) tools/dependencies_spec.py
test-dependencies-timed-spec: build/pathmemo-timed build/dependencies-timed
	$(PYTHON) tools/dependencies_spec.py --timed

DEPENDENCIES_RUN := build/pathmemo-run build/dependencies-run
test-dependencies: $(DEPENDENCIES_RUN) build/framework-stock build/dependencies-profile build/pathmemo-spec build/dependencies-spec
	$(PYTHON) tools/dependencies_bench.py
bench-dependencies: $(DEPENDENCIES_RUN) build/plans-run
	$(PYTHON) tools/dependencies_bench.py --bench $(BENCH_ARGS)

.PHONY: test-dependencies-units
test-dependencies-units: build/dependencies-src/framework.rs build/function-lib/libfunctions.rlib partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs plans/checks.rs pathmemo/checks.rs dependencies/checks.rs lists/checks.rs
	mkdir -p build/dependencies-test-src
	cp -R build/dependencies-src/. build/dependencies-test-src
	cat $< > build/dependencies-test-src/checks.rs
	echo 'use eval::fusion as candidate; const CANDIDATES: &[&str] = &["leaf","type","predicate","channel","pair","product","tests","all"];' >> build/dependencies-test-src/checks.rs
	cat partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs plans/checks.rs pathmemo/checks.rs dependencies/checks.rs >> build/dependencies-test-src/checks.rs
	cat lists/checks.rs >> build/dependencies-test-src/selector/mod.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --cfg after_cache --test build/dependencies-test-src/checks.rs -o build/test-dependencies
	build/test-dependencies -q
