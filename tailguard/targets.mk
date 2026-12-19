build/tailguard-src/framework.rs: build/scan-src/framework.rs tools/tailguard_source.py tailguard/plan.rs
	$(PYTHON) tools/tailguard_source.py

build/tailguard-profile: build/tailguard-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort --cfg after_cache --cfg contrast_counts --cfg tail_counts $< -o $@

build/tailguard-run: build/tailguard-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache $< -o $@

build/tailguard-src/spec.rs: build/tailguard-src/framework.rs extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > $@
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::fusion::configure("all"); eval::plans::configure("all"); eval::pathmemo::configure("bounded"); eval::tailguard::configure(\&mode);/' extend/spec.rs >> $@
build/tailguard-spec: build/tailguard-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O --cfg after_cache $< -o $@
build/tailguard-timed: build/tailguard-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache $< -o $@

.PHONY: test-tailguard-spec test-tailguard-timed-spec test-tailguard bench-tailguard
test-tailguard-spec: build/scan-spec build/tailguard-spec
	$(PYTHON) tools/tailguard_spec.py
test-tailguard-timed-spec: build/scan-timed build/tailguard-timed
	$(PYTHON) tools/tailguard_spec.py --timed

TAILGUARD_RUN := build/scan-run build/tailguard-run
test-tailguard: $(TAILGUARD_RUN) build/framework-stock build/tailguard-profile build/scan-spec build/tailguard-spec
	$(PYTHON) tools/tailguard_bench.py
bench-tailguard: $(TAILGUARD_RUN) build/framework-stock
	$(PYTHON) tools/tailguard_bench.py --bench $(BENCH_ARGS)

.PHONY: test-tailguard-units
test-tailguard-units: build/tailguard-src/framework.rs build/function-lib/libfunctions.rlib partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs plans/checks.rs pathmemo/checks.rs shades/checks.rs contrast/checks.rs scan/checks.rs tailguard/checks.rs lists/checks.rs
	mkdir -p build/tailguard-test-src
	cp -R build/tailguard-src/. build/tailguard-test-src
	cat $< > build/tailguard-test-src/checks.rs
	echo 'use eval::fusion as candidate; const CANDIDATES: &[&str] = &["leaf","type","predicate","channel","pair","product","tests","all"];' >> build/tailguard-test-src/checks.rs
	cat partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs plans/checks.rs pathmemo/checks.rs shades/checks.rs contrast/checks.rs scan/checks.rs tailguard/checks.rs >> build/tailguard-test-src/checks.rs
	cat lists/checks.rs >> build/tailguard-test-src/selector/mod.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --cfg after_cache --test build/tailguard-test-src/checks.rs -o build/test-tailguard
	build/test-tailguard -q

.PHONY: bench-tailguard-cycles
bench-tailguard-cycles: $(TAILGUARD_RUN)
	$(PYTHON) tools/tailguard_cycles.py --bench $(BENCH_ARGS)

.PHONY: bench-tailguard-control
bench-tailguard-control: build/tailguard-run
	$(PYTHON) tools/tailguard_control.py --bench $(BENCH_ARGS)
