build/shades-src/framework.rs: build/pathmemo-src/framework.rs tools/shades_source.py shades/cache.rs
	$(PYTHON) tools/shades_source.py

build/shades-profile: build/shades-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort --cfg after_cache --cfg shades_counts $< -o $@

build/shades-run: build/shades-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache $< -o $@

build/shades-src/spec.rs: build/shades-src/framework.rs extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > $@
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::fusion::configure("all"); eval::plans::configure("all"); eval::pathmemo::configure("bounded"); eval::shades::configure(\&mode);/' extend/spec.rs >> $@
build/shades-spec: build/shades-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O --cfg after_cache $< -o $@
build/shades-timed: build/shades-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache $< -o $@

.PHONY: test-shades-spec test-shades-timed-spec test-shades bench-shades
test-shades-spec: build/pathmemo-spec build/shades-spec
	$(PYTHON) tools/shades_spec.py
test-shades-timed-spec: build/pathmemo-timed build/shades-timed
	$(PYTHON) tools/shades_spec.py --timed

SHADES_RUN := build/pathmemo-run build/shades-run
test-shades: $(SHADES_RUN) build/framework-stock build/shades-profile build/pathmemo-spec build/shades-spec
	$(PYTHON) tools/shades_bench.py
bench-shades: $(SHADES_RUN) build/framework-stock
	$(PYTHON) tools/shades_bench.py --bench $(BENCH_ARGS)

.PHONY: test-shades-units
test-shades-units: build/shades-src/framework.rs build/function-lib/libfunctions.rlib partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs plans/checks.rs pathmemo/checks.rs shades/checks.rs lists/checks.rs
	mkdir -p build/shades-test-src
	cp -R build/shades-src/. build/shades-test-src
	cat $< > build/shades-test-src/checks.rs
	echo 'use eval::fusion as candidate; const CANDIDATES: &[&str] = &["leaf","type","predicate","channel","pair","product","tests","all"];' >> build/shades-test-src/checks.rs
	cat partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs plans/checks.rs pathmemo/checks.rs shades/checks.rs >> build/shades-test-src/checks.rs
	cat lists/checks.rs >> build/shades-test-src/selector/mod.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --cfg after_cache --test build/shades-test-src/checks.rs -o build/test-shades
	build/test-shades -q

.PHONY: bench-shades-cycles
bench-shades-cycles: $(SHADES_RUN)
	$(PYTHON) tools/shades_cycles.py --bench $(BENCH_ARGS)

.PHONY: bench-shades-memory
bench-shades-memory: $(SHADES_RUN)
	$(PYTHON) tools/shades_memory.py --bench $(BENCH_ARGS)

build/shades-trace-src/framework.rs: build/shades-src/framework.rs tools/shades_trace.py
	$(PYTHON) tools/shades_trace.py --prepare
build/shades-trace: build/shades-trace-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Cpanic=abort --cfg after_cache $< -o $@

.PHONY: test-shades-trace
test-shades-trace: build/shades-trace build/pathmemo-run
	$(PYTHON) tools/shades_trace.py
