LEAF_MODES := class block join
LEAF_FLAGS_block := --cfg leaf_block
LEAF_FLAGS_join := $(LEAF_FLAGS_block) --cfg leaf_join
LEAF_RUN := $(foreach v,$(LEAF_MODES),build/leaf-$(v)-run)
LEAF_METER := $(foreach v,$(LEAF_MODES),build/leaf-$(v)-meter)
LEAF_SPEC := $(foreach v,$(LEAF_MODES),build/leaf-$(v)-spec)
LEAF_TIMED := $(foreach v,$(LEAF_MODES),build/leaf-$(v)-timed)
LEAF_TESTS := $(foreach v,$(LEAF_MODES),build/leaf-$(v)-test)
LEAF_MAPS := $(foreach v,$(LEAF_MODES),build/leaf-$(v)-maps)

build/leaf-src/framework.rs: build/utility-src/framework.rs tools/leaf_source.py leaf/direct.rs
	$(PYTHON) tools/leaf_source.py
$(LEAF_RUN): build/leaf-%-run: build/leaf-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_stable) $(LEAF_FLAGS_$*) $< -o $@
build/leaf-%-counts: build/leaf-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_stable) $(LEAF_FLAGS_$*) --cfg leaf_counts $< -o $@
build/audit-leaf-meter-src/framework.rs: build/leaf-src/framework.rs tools/audit_source.py audit/traffic.rs
	$(PYTHON) tools/audit_source.py leaf meter
$(LEAF_METER): build/leaf-%-meter: build/audit-leaf-meter-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_stable) $(LEAF_FLAGS_$*) $< -o $@

build/leaf-src/spec.rs: build/leaf-src/framework.rs build/utility-src/spec.rs
	cmp $< build/utility-src/framework.rs
	cp build/utility-src/spec.rs $@
$(LEAF_SPEC): build/leaf-%-spec: build/leaf-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_stable) $(LEAF_FLAGS_$*) $< -o $@
$(LEAF_TIMED): build/leaf-%-timed: build/leaf-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_stable) $(LEAF_FLAGS_$*) $< -o $@

.PHONY: leaf test-leaf-spec test-leaf-timed-spec test-leaf bench-leaf
leaf: $(LEAF_RUN) build/utility-stable-run build/leaf-join-counts $(LEAF_METER) build/utility-stable-meter
test-leaf-spec: build/utility-stable-spec $(LEAF_SPEC)
	$(PYTHON) tools/leaf_spec.py
test-leaf-timed-spec: build/utility-stable-timed $(LEAF_TIMED)
	$(PYTHON) tools/leaf_spec.py --timed
test-leaf: leaf build/framework-stock
	$(PYTHON) tools/leaf_bench.py
bench-leaf: $(LEAF_RUN) build/utility-stable-run
	$(PYTHON) tools/leaf_bench.py --bench $(BENCH_ARGS)

build/leaf-test-src/checks.rs: build/leaf-src/framework.rs build/utility-test-src/checks.rs
	mkdir -p $(@D)
	cp -R build/leaf-src/. $(@D)
	cp build/utility-test-src/checks.rs $@
	cat lists/checks.rs segments/checks.rs >> $(@D)/selector/mod.rs
$(LEAF_TESTS): build/leaf-%-test: build/leaf-test-src/checks.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_stable) $(LEAF_FLAGS_$*) --test $< -o $@
build/leaf-maps-src/framework.rs: build/leaf-src/framework.rs tools/segments_mapped_source.py segments/maps.rs
	$(PYTHON) tools/segments_mapped_source.py leaf
$(LEAF_MAPS): build/leaf-%-maps: build/leaf-maps-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_stable) $(LEAF_FLAGS_$*) $< -o $@

.PHONY: test-leaf-units test-leaf-maps
test-leaf-units: $(LEAF_TESTS)
	set -e; for test in $^; do $$test -q; done
test-leaf-maps: $(LEAF_MAPS) $(LEAF_RUN) build/utility-stable-maps build/utility-stable-run $(LEAF_TIMED) build/utility-stable-timed
	$(PYTHON) tools/leaf_maps.py

.PHONY: bench-leaf-stock
bench-leaf-stock: build/leaf-join-run build/utility-stable-run build/audit-stock
	$(PYTHON) tools/leaf_stock.py --bench $(BENCH_ARGS)

.PHONY: bench-leaf-memory
bench-leaf-memory: $(LEAF_RUN) build/utility-stable-run
	LEAF_MEMORY=1 $(PYTHON) tools/leaf_bench.py --bench $(BENCH_ARGS)
