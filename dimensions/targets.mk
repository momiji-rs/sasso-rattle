build/dimensions-src/framework.rs: build/dispatch-src/framework.rs tools/dimensions_source.py dimensions/numbers.rs
	$(PYTHON) tools/dimensions_source.py

build/dimensions-src/spec.rs: build/dimensions-src/framework.rs extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > $@
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::fusion::configure(\&mode);/' extend/spec.rs >> $@

build/dimensions-%-run: build/dimensions-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg $* $< -o $@

build/dimensions-%-spec: build/dimensions-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O --cfg $* $< -o $@

build/dimensions-%-timed: build/dimensions-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg $* $< -o $@

SAME_MODES := retry single wide
.PHONY: test-dimensions-spec test-dimensions-timed-spec
test-dimensions-spec: build/dispatch-direct-spec $(foreach v,$(SAME_MODES),build/dimensions-$(v)-spec)
	$(PYTHON) tools/dimensions_spec.py
test-dimensions-timed-spec: build/dispatch-direct-timed $(foreach v,$(SAME_MODES),build/dimensions-$(v)-timed)
	$(PYTHON) tools/dimensions_spec.py --timed

build/dimensions-%-audit-src/framework.rs: build/%-src/framework.rs tools/dimensions_audit.py values/census.rs
	$(PYTHON) tools/dimensions_audit.py $*

# Give the three rustc processes one shared, read-only source tree.
.SECONDARY: build/dimensions-dimensions-audit-src/framework.rs build/dimensions-dispatch-audit-src/framework.rs
build/dimensions-base-audit: build/dimensions-dispatch-audit-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort --cfg numeric_counts $< -o $@
build/dimensions-%-audit: build/dimensions-dimensions-audit-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort --cfg numeric_counts --cfg $* $< -o $@

.PHONY: test-dimensions-units
test-dimensions-units: build/dimensions-src/framework.rs build/function-lib/libfunctions.rlib partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs
	cat $< > build/dimensions-src/checks.rs
	echo 'use eval::fusion as candidate; const CANDIDATES: &[&str] = &["leaf","type","predicate","channel","pair","product","tests","all"];' >> build/dimensions-src/checks.rs
	cat partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs >> build/dimensions-src/checks.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --test build/dimensions-src/checks.rs -o build/test-dimensions
	build/test-dimensions -q

DIMENSIONS_RUN := build/dispatch-direct-run $(foreach v,$(SAME_MODES),build/dimensions-$(v)-run)
.PHONY: test-dimensions bench-dimensions
test-dimensions: $(DIMENSIONS_RUN) build/framework-stock build/dispatch-direct-spec $(foreach v,$(SAME_MODES),build/dimensions-$(v)-spec) $(foreach v,base $(SAME_MODES),build/dimensions-$(v)-audit)
	$(PYTHON) tools/dimensions_bench.py
bench-dimensions: $(DIMENSIONS_RUN)
	$(PYTHON) tools/dimensions_bench.py --bench $(BENCH_ARGS)

.PHONY: bench-dimensions-total
bench-dimensions-total: build/audit-stock build/dispatch-direct-run build/dimensions-single-run
	$(PYTHON) tools/dimensions_total.py $(BENCH_ARGS)
