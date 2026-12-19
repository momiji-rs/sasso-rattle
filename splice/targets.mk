SPLICE_MODES := single buffer append
SPLICE_FLAGS_buffer := --cfg splice_buffer
SPLICE_FLAGS_append := $(SPLICE_FLAGS_buffer) --cfg splice_append
SPLICE_RUN := $(foreach v,$(SPLICE_MODES),build/splice-$(v)-run)
SPLICE_METER := $(foreach v,$(SPLICE_MODES),build/splice-$(v)-meter)
SPLICE_SPEC := $(foreach v,$(SPLICE_MODES),build/splice-$(v)-spec)
SPLICE_TIMED := $(foreach v,$(SPLICE_MODES),build/splice-$(v)-timed)
SPLICE_TESTS := $(foreach v,$(SPLICE_MODES),build/splice-$(v)-test)
SPLICE_MAPS := $(foreach v,$(SPLICE_MODES),build/splice-$(v)-maps)

build/splice-src/framework.rs: build/arguments-src/framework.rs tools/splice_source.py splice/shared.rs splice/append.rs
	$(PYTHON) tools/splice_source.py
$(SPLICE_RUN): build/splice-%-run: build/splice-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(ARG_CFG) $(SPLICE_FLAGS_$*) $< -o $@
build/splice-counts: build/splice-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(ARG_CFG) $(SPLICE_FLAGS_append) --cfg splice_counts $< -o $@
build/audit-splice-meter-src/framework.rs: build/splice-src/framework.rs tools/audit_source.py audit/traffic.rs
	$(PYTHON) tools/audit_source.py splice meter
$(SPLICE_METER): build/splice-%-meter: build/audit-splice-meter-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(ARG_CFG) $(SPLICE_FLAGS_$*) $< -o $@

build/splice-src/spec.rs: build/splice-src/framework.rs build/arguments-src/spec.rs
	cmp $< build/arguments-src/framework.rs
	cp build/arguments-src/spec.rs $@
$(SPLICE_SPEC): build/splice-%-spec: build/splice-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O $(ARG_CFG) $(SPLICE_FLAGS_$*) $< -o $@
$(SPLICE_TIMED): build/splice-%-timed: build/splice-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(ARG_CFG) $(SPLICE_FLAGS_$*) $< -o $@

.PHONY: splice test-splice-spec test-splice-timed-spec test-splice bench-splice
splice: $(SPLICE_RUN) build/arguments-pos-run build/splice-counts $(SPLICE_METER) build/arguments-meter
test-splice-spec: build/arguments-pos-spec $(SPLICE_SPEC)
	$(PYTHON) tools/splice_spec.py
test-splice-timed-spec: build/arguments-pos-timed $(SPLICE_TIMED)
	$(PYTHON) tools/splice_spec.py --timed
test-splice: splice build/framework-stock
	$(PYTHON) tools/splice_bench.py
bench-splice: $(SPLICE_RUN) build/arguments-pos-run
	$(PYTHON) tools/splice_bench.py --bench $(BENCH_ARGS)

build/splice-test-src/checks.rs: build/splice-src/framework.rs build/arguments-test-src/checks.rs
	mkdir -p $(@D)
	cp -R build/splice-src/. $(@D)
	cp build/arguments-test-src/checks.rs $@
	cat lists/checks.rs segments/checks.rs >> $(@D)/selector/mod.rs
$(SPLICE_TESTS): build/splice-%-test: build/splice-test-src/checks.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(ARG_CFG) $(SPLICE_FLAGS_$*) --test $< -o $@
build/splice-maps-src/framework.rs: build/splice-src/framework.rs tools/segments_mapped_source.py segments/maps.rs
	$(PYTHON) tools/segments_mapped_source.py splice
$(SPLICE_MAPS): build/splice-%-maps: build/splice-maps-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(ARG_CFG) $(SPLICE_FLAGS_$*) $< -o $@

.PHONY: test-splice-units test-splice-maps
test-splice-units: $(SPLICE_TESTS)
	set -e; for test in $^; do $$test -q; done
test-splice-maps: $(SPLICE_MAPS) $(SPLICE_RUN) build/arguments-pos-maps build/arguments-pos-run
	$(PYTHON) tools/splice_maps.py

.PHONY: bench-splice-stock
bench-splice-stock: build/splice-append-run build/arguments-pos-run build/audit-stock
	$(PYTHON) tools/splice_stock.py --bench $(BENCH_ARGS)

.PHONY: bench-splice-memory
bench-splice-memory: $(SPLICE_RUN) build/arguments-pos-run
	SPLICE_MEMORY=1 $(PYTHON) tools/splice_bench.py --bench $(BENCH_ARGS)
