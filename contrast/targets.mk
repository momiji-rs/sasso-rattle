build/contrast-src/framework.rs: build/shades-src/framework.rs tools/contrast_source.py contrast/plan.rs
	$(PYTHON) tools/contrast_source.py

build/contrast-profile: build/contrast-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort --cfg after_cache --cfg contrast_counts $< -o $@

build/contrast-run: build/contrast-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache $< -o $@

build/contrast-src/spec.rs: build/contrast-src/framework.rs extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > $@
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::fusion::configure("all"); eval::plans::configure("all"); eval::pathmemo::configure("bounded"); eval::contrast::configure(\&mode);/' extend/spec.rs >> $@
build/contrast-spec: build/contrast-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O --cfg after_cache $< -o $@
build/contrast-timed: build/contrast-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache $< -o $@

.PHONY: test-contrast-spec test-contrast-timed-spec test-contrast bench-contrast
test-contrast-spec: build/pathmemo-spec build/contrast-spec
	$(PYTHON) tools/contrast_spec.py
test-contrast-timed-spec: build/pathmemo-timed build/contrast-timed
	$(PYTHON) tools/contrast_spec.py --timed

CONTRAST_RUN := build/pathmemo-run build/contrast-run
test-contrast: $(CONTRAST_RUN) build/framework-stock build/contrast-profile build/pathmemo-spec build/contrast-spec
	$(PYTHON) tools/contrast_bench.py
bench-contrast: $(CONTRAST_RUN) build/framework-stock
	$(PYTHON) tools/contrast_bench.py --bench $(BENCH_ARGS)

.PHONY: test-contrast-units
test-contrast-units: build/contrast-src/framework.rs build/function-lib/libfunctions.rlib partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs plans/checks.rs pathmemo/checks.rs shades/checks.rs contrast/checks.rs lists/checks.rs
	mkdir -p build/contrast-test-src
	cp -R build/contrast-src/. build/contrast-test-src
	cat $< > build/contrast-test-src/checks.rs
	echo 'use eval::fusion as candidate; const CANDIDATES: &[&str] = &["leaf","type","predicate","channel","pair","product","tests","all"];' >> build/contrast-test-src/checks.rs
	cat partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs plans/checks.rs pathmemo/checks.rs shades/checks.rs contrast/checks.rs >> build/contrast-test-src/checks.rs
	cat lists/checks.rs >> build/contrast-test-src/selector/mod.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --cfg after_cache --test build/contrast-test-src/checks.rs -o build/test-contrast
	build/test-contrast -q

.PHONY: bench-contrast-cycles
bench-contrast-cycles: $(CONTRAST_RUN)
	$(PYTHON) tools/contrast_cycles.py --bench $(BENCH_ARGS)

.PHONY: bench-contrast-memory
bench-contrast-memory: $(CONTRAST_RUN)
	$(PYTHON) tools/contrast_memory.py --bench $(BENCH_ARGS)

.PHONY: test-contrast-matrix
test-contrast-matrix: $(CONTRAST_RUN) build/framework-stock build/contrast-profile
	$(PYTHON) tools/contrast_matrix.py

build/contrast-stop-src/framework.rs: build/contrast-src/framework.rs tools/contrast_stop_source.py
	$(PYTHON) tools/contrast_stop_source.py

build/contrast-stop: build/contrast-stop-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache $< -o $@
build/contrast-stop-profile: build/contrast-stop-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Cpanic=abort --cfg after_cache --cfg contrast_counts $< -o $@
build/contrast-stop-timed: build/contrast-stop-src/framework.rs extend/spec.rs build/function-lib/libfunctions.rlib
	sed '/^fn main() {/,/^}/d' $< > build/contrast-stop-src/spec.rs
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::fusion::configure("all"); eval::plans::configure("all"); eval::pathmemo::configure("bounded"); eval::contrast::configure(\&mode);/' extend/spec.rs >> build/contrast-stop-src/spec.rs
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache build/contrast-stop-src/spec.rs -o $@

.PHONY: test-contrast-stop bench-contrast-stop
test-contrast-stop: build/contrast-stop build/contrast-stop-profile build/contrast-stop-timed build/pathmemo-timed build/pathmemo-run
	$(PYTHON) tools/contrast_stop.py
bench-contrast-stop: build/contrast-stop build/pathmemo-run
	$(PYTHON) tools/contrast_stop.py --bench $(BENCH_ARGS)
