UTILITY_MODES := prefix split stable
UTILITY_FLAGS_split := --cfg utility_split
UTILITY_FLAGS_stable := $(UTILITY_FLAGS_split) --cfg utility_stable
UTILITY_FLAGS_off := --cfg utility_off
UTILITY_RUN := $(foreach v,$(UTILITY_MODES),build/utility-$(v)-run)
UTILITY_METER := $(foreach v,$(UTILITY_MODES),build/utility-$(v)-meter)
UTILITY_SPEC := $(foreach v,$(UTILITY_MODES),build/utility-$(v)-spec)
UTILITY_TIMED := $(foreach v,$(UTILITY_MODES),build/utility-$(v)-timed)
UTILITY_TESTS := $(foreach v,$(UTILITY_MODES),build/utility-$(v)-test)
UTILITY_MAPS := $(foreach v,$(UTILITY_MODES),build/utility-$(v)-maps)

build/utility-src/framework.rs: build/splice-src/framework.rs tools/utility_source.py utility/plan.rs licm/plan.rs
	$(PYTHON) tools/utility_source.py
$(UTILITY_RUN): build/utility-%-run: build/utility-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_$*) $< -o $@
build/utility-%-counts: build/utility-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_$*) --cfg utility_counts $< -o $@
build/audit-utility-meter-src/framework.rs: build/utility-src/framework.rs tools/audit_source.py audit/traffic.rs
	$(PYTHON) tools/audit_source.py utility meter
$(UTILITY_METER): build/utility-%-meter: build/audit-utility-meter-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_$*) $< -o $@

build/utility-src/spec.rs: build/utility-src/framework.rs build/splice-src/spec.rs
	cmp $< build/splice-src/framework.rs
	cp build/splice-src/spec.rs $@
$(UTILITY_SPEC): build/utility-%-spec: build/utility-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_$*) $< -o $@
$(UTILITY_TIMED): build/utility-%-timed: build/utility-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_$*) $< -o $@

.PHONY: utility test-utility-spec test-utility-timed-spec test-utility bench-utility
utility: $(UTILITY_RUN) build/splice-append-run build/utility-off-counts build/utility-stable-counts $(UTILITY_METER) build/splice-append-meter
test-utility-spec: build/splice-append-spec $(UTILITY_SPEC)
	$(PYTHON) tools/utility_spec.py
test-utility-timed-spec: build/splice-append-timed $(UTILITY_TIMED)
	$(PYTHON) tools/utility_spec.py --timed
test-utility: utility build/framework-stock
	$(PYTHON) tools/utility_bench.py
bench-utility: $(UTILITY_RUN) build/splice-append-run
	$(PYTHON) tools/utility_bench.py --bench $(BENCH_ARGS)

build/utility-test-src/checks.rs: build/utility-src/framework.rs build/splice-test-src/checks.rs
	mkdir -p $(@D)
	cp -R build/utility-src/. $(@D)
	cp build/splice-test-src/checks.rs $@
	cat lists/checks.rs segments/checks.rs >> $(@D)/selector/mod.rs
$(UTILITY_TESTS): build/utility-%-test: build/utility-test-src/checks.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_$*) --test $< -o $@
build/utility-maps-src/framework.rs: build/utility-src/framework.rs tools/segments_mapped_source.py segments/maps.rs
	$(PYTHON) tools/segments_mapped_source.py utility
$(UTILITY_MAPS): build/utility-%-maps: build/utility-maps-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_$*) $< -o $@

.PHONY: test-utility-units test-utility-maps
test-utility-units: $(UTILITY_TESTS)
	set -e; for test in $^; do $$test -q; done
test-utility-maps: $(UTILITY_MAPS) $(UTILITY_RUN) build/splice-append-maps build/splice-append-run $(UTILITY_TIMED) build/splice-append-timed
	$(PYTHON) tools/utility_maps.py

.PHONY: bench-utility-stock
bench-utility-stock: build/utility-stable-run build/splice-append-run build/audit-stock
	$(PYTHON) tools/utility_stock.py --bench $(BENCH_ARGS)

.PHONY: bench-utility-memory
bench-utility-memory: $(UTILITY_RUN) build/splice-append-run
	UTILITY_MEMORY=1 $(PYTHON) tools/utility_bench.py --bench $(BENCH_ARGS)

.PHONY: bench-utility-control
bench-utility-control: build/utility-stable-run build/splice-append-run
	UTILITY_CONTROL=1 $(PYTHON) tools/utility_stock.py --bench $(BENCH_ARGS)
