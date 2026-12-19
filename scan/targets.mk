build/scan-src/framework.rs: build/contrast-src/framework.rs tools/scan_source.py scan/plan.rs
	$(PYTHON) tools/scan_source.py

build/scan-profile: build/scan-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort --cfg after_cache --cfg contrast_counts --cfg scan_counts $< -o $@

build/scan-run: build/scan-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache $< -o $@

build/scan-src/spec.rs: build/scan-src/framework.rs extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > $@
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::fusion::configure("all"); eval::plans::configure("all"); eval::pathmemo::configure("bounded"); eval::scan::configure(\&mode);/' extend/spec.rs >> $@
build/scan-spec: build/scan-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O --cfg after_cache $< -o $@
build/scan-timed: build/scan-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache $< -o $@

.PHONY: test-scan-spec test-scan-timed-spec test-scan bench-scan
test-scan-spec: build/contrast-spec build/scan-spec
	$(PYTHON) tools/scan_spec.py
test-scan-timed-spec: build/contrast-timed build/scan-timed
	$(PYTHON) tools/scan_spec.py --timed

SCAN_RUN := build/contrast-run build/scan-run
test-scan: $(SCAN_RUN) build/framework-stock build/scan-profile build/contrast-spec build/scan-spec
	$(PYTHON) tools/scan_bench.py
bench-scan: $(SCAN_RUN) build/framework-stock
	$(PYTHON) tools/scan_bench.py --bench $(BENCH_ARGS)

.PHONY: test-scan-units
test-scan-units: build/scan-src/framework.rs build/function-lib/libfunctions.rlib partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs plans/checks.rs pathmemo/checks.rs shades/checks.rs contrast/checks.rs scan/checks.rs lists/checks.rs
	mkdir -p build/scan-test-src
	cp -R build/scan-src/. build/scan-test-src
	cat $< > build/scan-test-src/checks.rs
	echo 'use eval::fusion as candidate; const CANDIDATES: &[&str] = &["leaf","type","predicate","channel","pair","product","tests","all"];' >> build/scan-test-src/checks.rs
	cat partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs plans/checks.rs pathmemo/checks.rs shades/checks.rs contrast/checks.rs scan/checks.rs >> build/scan-test-src/checks.rs
	cat lists/checks.rs >> build/scan-test-src/selector/mod.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --cfg after_cache --test build/scan-test-src/checks.rs -o build/test-scan
	build/test-scan -q

.PHONY: bench-scan-cycles
bench-scan-cycles: $(SCAN_RUN)
	$(PYTHON) tools/scan_cycles.py --bench $(BENCH_ARGS)

.PHONY: bench-scan-memory
bench-scan-memory: $(SCAN_RUN)
	$(PYTHON) tools/scan_memory.py --bench $(BENCH_ARGS)

.PHONY: test-scan-matrix
test-scan-matrix: $(SCAN_RUN) build/framework-stock build/scan-profile
	$(PYTHON) tools/scan_matrix.py

.PHONY: bench-scan-styles
bench-scan-styles: build/pathmemo-run build/scan-run
	$(PYTHON) tools/scan_styles.py --bench $(BENCH_ARGS)
