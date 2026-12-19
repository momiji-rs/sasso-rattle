ARG_MODES := pos args wide
ARG_CFG := --cfg after_cache $(SEGMENT_FLAGS_thin)
ARG_FLAGS_args := --cfg argument_leaves
ARG_FLAGS_wide := --cfg all_leaves
ARG_RUN := $(foreach v,$(ARG_MODES),build/arguments-$(v)-run)
ARG_SPEC := $(foreach v,$(ARG_MODES),build/arguments-$(v)-spec)
ARG_TIMED := $(foreach v,$(ARG_MODES),build/arguments-$(v)-timed)

build/arguments-src/framework.rs: build/segments-src/framework.rs tools/arguments_source.py arguments/leaves.rs arguments/positional.rs.in
	$(PYTHON) tools/arguments_source.py
$(ARG_RUN): build/arguments-%-run: build/arguments-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(ARG_CFG) $(ARG_FLAGS_$*) $< -o $@
build/arguments-counts: build/arguments-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(ARG_CFG) $(ARG_FLAGS_wide) --cfg argument_counts $< -o $@

build/arguments-src/spec.rs: build/arguments-src/framework.rs build/segments-src/spec.rs
	cmp $< build/segments-src/framework.rs
	cp build/segments-src/spec.rs $@
$(ARG_SPEC): build/arguments-%-spec: build/arguments-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O $(ARG_CFG) $(ARG_FLAGS_$*) $< -o $@
$(ARG_TIMED): build/arguments-%-timed: build/arguments-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(ARG_CFG) $(ARG_FLAGS_$*) $< -o $@

.PHONY: arguments test-arguments-spec test-arguments-timed-spec
arguments: $(ARG_RUN) build/segments-thin-run build/arguments-counts
test-arguments-spec: build/arg-scratch-spec build/segments-thin-spec $(ARG_SPEC)
	$(PYTHON) tools/arguments_spec.py
test-arguments-timed-spec: build/arg-scratch-timed build/segments-thin-timed $(ARG_TIMED)
	$(PYTHON) tools/arguments_spec.py --timed

ARG_TESTS := $(foreach v,$(ARG_MODES),build/arguments-$(v)-test)
ARG_MAPS := $(foreach v,$(ARG_MODES),build/arguments-$(v)-maps)
build/arguments-test-src/checks.rs: build/arguments-src/framework.rs build/segments-test-src/checks.rs
	mkdir -p $(@D)
	cp -R build/arguments-src/. $(@D)
	cmp $< build/segments-src/framework.rs
	cp build/segments-test-src/checks.rs $@
	cat lists/checks.rs segments/checks.rs >> $(@D)/selector/mod.rs
$(ARG_TESTS): build/arguments-%-test: build/arguments-test-src/checks.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(ARG_CFG) $(ARG_FLAGS_$*) --test $< -o $@
build/arguments-maps-src/framework.rs: build/arguments-src/framework.rs tools/segments_mapped_source.py segments/maps.rs
	$(PYTHON) tools/segments_mapped_source.py arguments
$(ARG_MAPS): build/arguments-%-maps: build/arguments-maps-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(ARG_CFG) $(ARG_FLAGS_$*) $< -o $@
.PHONY: test-arguments-units test-arguments-maps test-arguments bench-arguments
test-arguments-units: $(ARG_TESTS) build/arg-scratch-test
	set -e; for test in $^; do $$test -q; done
test-arguments-maps: build/arg-scratch-maps build/arg-scratch-run $(ARG_MAPS) $(ARG_RUN) build/segments-thin-maps build/segments-thin-run
	$(PYTHON) tools/arguments_maps.py
test-arguments: arguments build/arg-scratch-run build/arg-scratch-meter build/arguments-meter build/segments-thin-meter build/framework-stock
	$(PYTHON) tools/arguments_bench.py
bench-arguments: $(ARG_RUN) build/segments-thin-run
	$(PYTHON) tools/arguments_bench.py --bench $(BENCH_ARGS)

# Compare a separate global-call buffer with the positional loop alone.
build/arg-scratch-src/framework.rs: build/arguments-src/framework.rs tools/arguments_scratch.py
	$(PYTHON) tools/arguments_scratch.py
build/arg-scratch-run: build/arg-scratch-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(ARG_CFG) $< -o $@
build/arg-scratch-src/spec.rs: build/arg-scratch-src/framework.rs build/arguments-src/spec.rs
	cp build/arguments-src/spec.rs $@
build/arg-scratch-spec: build/arg-scratch-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O $(ARG_CFG) $< -o $@
build/arg-scratch-timed: build/arg-scratch-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(ARG_CFG) $< -o $@
build/arg-scratch-maps-src/framework.rs: build/arg-scratch-src/framework.rs tools/segments_mapped_source.py segments/maps.rs
	$(PYTHON) tools/segments_mapped_source.py arg-scratch
build/arg-scratch-maps: build/arg-scratch-maps-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(ARG_CFG) $< -o $@
build/arg-scratch-test-src/checks.rs: build/arg-scratch-src/framework.rs build/segments-test-src/checks.rs
	mkdir -p $(@D)
	cp -R build/arg-scratch-src/. $(@D)
	cp build/segments-test-src/checks.rs $@
	cat lists/checks.rs segments/checks.rs >> $(@D)/selector/mod.rs
build/arg-scratch-test: build/arg-scratch-test-src/checks.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(ARG_CFG) --test $< -o $@
build/audit-arg-scratch-meter-src/framework.rs: build/arg-scratch-src/framework.rs tools/audit_source.py audit/traffic.rs
	$(PYTHON) tools/audit_source.py arg-scratch meter
build/audit-arguments-meter-src/framework.rs: build/arguments-src/framework.rs tools/audit_source.py audit/traffic.rs
	$(PYTHON) tools/audit_source.py arguments meter
build/arg-scratch-meter build/arguments-meter: build/%-meter: build/audit-%-meter-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(ARG_CFG) $< -o $@

.PHONY: bench-arguments-scratch
bench-arguments-scratch: build/arg-scratch-run build/arguments-pos-run build/segments-thin-run
	ARGUMENTS_SCRATCH=1 $(PYTHON) tools/arguments_bench.py --bench $(BENCH_ARGS)
