build/plans-src/framework.rs: build/lists-src/framework.rs tools/plans_source.py plans/plan.rs
	$(PYTHON) tools/plans_source.py

build/plans-profile: build/plans-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort --cfg after_cache --cfg plan_counts $< -o $@

build/plans-run: build/plans-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache $< -o $@

build/plans-src/spec.rs: build/plans-src/framework.rs extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > $@
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::fusion::configure("all"); eval::plans::configure(\&mode);/' extend/spec.rs >> $@
build/plans-spec: build/plans-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O --cfg after_cache $< -o $@
build/plans-timed: build/plans-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache $< -o $@

.PHONY: test-plans-spec test-plans-timed-spec test-plans bench-plans
test-plans-spec: build/lists-after_cache-spec build/plans-spec
	$(PYTHON) tools/plans_spec.py
test-plans-timed-spec: build/lists-after_cache-timed build/plans-timed
	$(PYTHON) tools/plans_spec.py --timed

PLANS_RUN := build/lists-after_cache-run build/plans-run
test-plans: $(PLANS_RUN) build/framework-stock build/plans-profile build/lists-after_cache-spec build/plans-spec
	$(PYTHON) tools/plans_bench.py
bench-plans: $(PLANS_RUN)
	$(PYTHON) tools/plans_bench.py --bench $(BENCH_ARGS)

.PHONY: test-plans-units
test-plans-units: build/plans-src/framework.rs build/function-lib/libfunctions.rlib partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs plans/checks.rs lists/checks.rs
	mkdir -p build/plans-test-src
	cp -R build/plans-src/. build/plans-test-src
	cat $< > build/plans-test-src/checks.rs
	echo 'use eval::fusion as candidate; const CANDIDATES: &[&str] = &["leaf","type","predicate","channel","pair","product","tests","all"];' >> build/plans-test-src/checks.rs
	cat partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs plans/checks.rs >> build/plans-test-src/checks.rs
	cat lists/checks.rs >> build/plans-test-src/selector/mod.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --cfg after_cache --test build/plans-test-src/checks.rs -o build/test-plans
	build/test-plans -q
