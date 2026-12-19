build/licm-src/framework.rs: build/pathmemo-src/framework.rs tools/licm_source.py licm/plan.rs
	$(PYTHON) tools/licm_source.py

build/licm-profile: build/licm-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort --cfg after_cache --cfg licm_counts $< -o $@

build/licm-run: build/licm-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache $< -o $@

build/licm-src/spec.rs: build/licm-src/framework.rs extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > $@
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::fusion::configure("all"); eval::plans::configure("all"); eval::pathmemo::configure("bounded"); eval::licm::configure(\&mode);/' extend/spec.rs >> $@
build/licm-spec: build/licm-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O --cfg after_cache $< -o $@
build/licm-timed: build/licm-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache $< -o $@

.PHONY: test-licm-spec test-licm-timed-spec test-licm bench-licm
test-licm-spec: build/pathmemo-spec build/licm-spec
	$(PYTHON) tools/licm_spec.py
test-licm-timed-spec: build/pathmemo-timed build/licm-timed
	$(PYTHON) tools/licm_spec.py --timed

LICM_RUN := build/pathmemo-run build/licm-run
test-licm: $(LICM_RUN) build/framework-stock build/licm-profile build/pathmemo-spec build/licm-spec
	$(PYTHON) tools/licm_bench.py
bench-licm: $(LICM_RUN) build/framework-stock
	$(PYTHON) tools/licm_bench.py --bench $(BENCH_ARGS)

.PHONY: test-licm-units
test-licm-units: build/licm-src/framework.rs build/function-lib/libfunctions.rlib partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs plans/checks.rs pathmemo/checks.rs licm/checks.rs lists/checks.rs
	mkdir -p build/licm-test-src
	cp -R build/licm-src/. build/licm-test-src
	cat $< > build/licm-test-src/checks.rs
	echo 'use eval::fusion as candidate; const CANDIDATES: &[&str] = &["leaf","type","predicate","channel","pair","product","tests","all"];' >> build/licm-test-src/checks.rs
	cat partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs plans/checks.rs pathmemo/checks.rs licm/checks.rs >> build/licm-test-src/checks.rs
	cat lists/checks.rs >> build/licm-test-src/selector/mod.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --cfg after_cache --test build/licm-test-src/checks.rs -o build/test-licm
	build/test-licm -q

.PHONY: bench-licm-cycles
bench-licm-cycles: $(LICM_RUN)
	$(PYTHON) tools/licm_cycles.py --bench $(BENCH_ARGS)
