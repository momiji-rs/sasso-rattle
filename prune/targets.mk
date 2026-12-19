PRUNE_MODES := miss bare stream
PRUNE_FLAGS_bare := --cfg prune_bare
PRUNE_FLAGS_stream := $(PRUNE_FLAGS_bare) --cfg prune_stream
PRUNE_RUN := $(foreach v,$(PRUNE_MODES),build/prune-$(v)-run)
PRUNE_METER := $(foreach v,$(PRUNE_MODES),build/prune-$(v)-meter)
PRUNE_SPEC := $(foreach v,$(PRUNE_MODES),build/prune-$(v)-spec)
PRUNE_TIMED := $(foreach v,$(PRUNE_MODES),build/prune-$(v)-timed)
PRUNE_TESTS := $(foreach v,$(PRUNE_MODES),build/prune-$(v)-test)
PRUNE_MAPS := $(foreach v,$(PRUNE_MODES),build/prune-$(v)-maps)

build/prune-src/framework.rs: build/leaf-src/framework.rs tools/prune_source.py prune/paths.rs
	$(PYTHON) tools/prune_source.py
$(PRUNE_RUN): build/prune-%-run: build/prune-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_stable) $(LEAF_FLAGS_join) $(PRUNE_FLAGS_$*) $< -o $@
build/prune-%-counts: build/prune-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_stable) $(LEAF_FLAGS_join) $(PRUNE_FLAGS_$*) --cfg prune_counts $< -o $@
build/audit-prune-meter-src/framework.rs: build/prune-src/framework.rs tools/audit_source.py audit/traffic.rs
	$(PYTHON) tools/audit_source.py prune meter
$(PRUNE_METER): build/prune-%-meter: build/audit-prune-meter-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_stable) $(LEAF_FLAGS_join) $(PRUNE_FLAGS_$*) $< -o $@

build/prune-src/spec.rs: build/prune-src/framework.rs build/leaf-src/spec.rs
	cmp $< build/leaf-src/framework.rs
	cp build/leaf-src/spec.rs $@
$(PRUNE_SPEC): build/prune-%-spec: build/prune-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_stable) $(LEAF_FLAGS_join) $(PRUNE_FLAGS_$*) $< -o $@
$(PRUNE_TIMED): build/prune-%-timed: build/prune-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_stable) $(LEAF_FLAGS_join) $(PRUNE_FLAGS_$*) $< -o $@

.PHONY: prune test-prune-spec test-prune-timed-spec test-prune bench-prune
prune: $(PRUNE_RUN) build/leaf-join-run build/prune-stream-counts $(PRUNE_METER) build/leaf-join-meter
test-prune-spec: build/leaf-join-spec $(PRUNE_SPEC)
	$(PYTHON) tools/prune_spec.py
test-prune-timed-spec: build/leaf-join-timed $(PRUNE_TIMED)
	$(PYTHON) tools/prune_spec.py --timed
test-prune: prune build/framework-stock
	$(PYTHON) tools/prune_bench.py
bench-prune: $(PRUNE_RUN) build/leaf-join-run
	$(PYTHON) tools/prune_bench.py --bench $(BENCH_ARGS)

build/prune-test-src/checks.rs: build/prune-src/framework.rs build/leaf-test-src/checks.rs prune/checks.rs
	mkdir -p $(@D)
	cp -R build/prune-src/. $(@D)
	cp build/leaf-test-src/checks.rs $@
	cat lists/checks.rs segments/checks.rs prune/checks.rs >> $(@D)/selector/mod.rs
$(PRUNE_TESTS): build/prune-%-test: build/prune-test-src/checks.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_stable) $(LEAF_FLAGS_join) $(PRUNE_FLAGS_$*) --test $< -o $@
build/prune-maps-src/framework.rs: build/prune-src/framework.rs tools/segments_mapped_source.py segments/maps.rs
	$(PYTHON) tools/segments_mapped_source.py prune
$(PRUNE_MAPS): build/prune-%-maps: build/prune-maps-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_stable) $(LEAF_FLAGS_join) $(PRUNE_FLAGS_$*) $< -o $@

.PHONY: test-prune-units test-prune-maps
test-prune-units: $(PRUNE_TESTS)
	set -e; for test in $^; do $$test -q; done
test-prune-maps: $(PRUNE_MAPS) $(PRUNE_RUN) build/leaf-join-maps build/leaf-join-run $(PRUNE_TIMED) build/leaf-join-timed
	$(PYTHON) tools/prune_maps.py

.PHONY: bench-prune-stock
bench-prune-stock: build/prune-stream-run build/leaf-join-run build/audit-stock
	$(PYTHON) tools/prune_stock.py --bench $(BENCH_ARGS)

.PHONY: bench-prune-memory
bench-prune-memory: $(PRUNE_RUN) build/leaf-join-run
	PRUNE_MEMORY=1 $(PYTHON) tools/prune_bench.py --bench $(BENCH_ARGS)

build/prune-observer-src/framework.rs: build/leaf-src/framework.rs tools/prune_observer.py
	$(PYTHON) tools/prune_observer.py
build/prune-observer: build/prune-observer-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_stable) $(LEAF_FLAGS_join) $< -o $@
test-prune: build/prune-observer
