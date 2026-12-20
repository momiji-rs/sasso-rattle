ADAPTIVE_CFG := $(CHROMA_CFG) $(CHROMA_FLAGS_pairs)
ADAPTIVE_MODES := recent history more
ADAPTIVE_FLAGS_history := --cfg long_history
ADAPTIVE_FLAGS_more := --cfg long_history --cfg more_values
ADAPTIVE_RUN := $(foreach m,$(ADAPTIVE_MODES),build/adaptive-$(m)-run)
ADAPTIVE_PROBES := $(ADAPTIVE_RUN:-run=-probe)

build/adaptive-probe-src/framework.rs: build/adaptive-src/framework.rs tools/adaptive_probe.py
	$(PYTHON) tools/adaptive_probe.py
$(ADAPTIVE_PROBES): build/adaptive-%-probe: build/adaptive-probe-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort --cfg chroma_counts $(ADAPTIVE_CFG) $(ADAPTIVE_FLAGS_$*) $< -o $@

ADAPTIVE_SPEC := $(ADAPTIVE_RUN:-run=-spec)
ADAPTIVE_TIMED := $(ADAPTIVE_RUN:-run=-timed)
ADAPTIVE_TESTS := $(ADAPTIVE_RUN:-run=-test)
ADAPTIVE_MAPS := $(ADAPTIVE_RUN:-run=-maps)
build/adaptive-src/framework.rs: build/chroma-src/framework.rs tools/adaptive_source.py adaptive/pool.rs
	$(PYTHON) tools/adaptive_source.py
$(ADAPTIVE_RUN): build/adaptive-%-run: build/adaptive-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(ADAPTIVE_CFG) $(ADAPTIVE_FLAGS_$*) $< -o $@
build/adaptive-src/spec.rs: build/adaptive-src/framework.rs build/reads-src/spec.rs
	cmp $< build/reads-src/framework.rs
	cp build/reads-src/spec.rs $@
$(ADAPTIVE_SPEC): build/adaptive-%-spec: build/adaptive-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O $(ADAPTIVE_CFG) $(ADAPTIVE_FLAGS_$*) $< -o $@
$(ADAPTIVE_TIMED): build/adaptive-%-timed: build/adaptive-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(ADAPTIVE_CFG) $(ADAPTIVE_FLAGS_$*) $< -o $@
build/adaptive-test-src/checks.rs: build/adaptive-src/framework.rs build/reads-test-src/checks.rs
	mkdir -p $(@D)
	cp -R build/adaptive-src/. $(@D)
	cp build/reads-test-src/checks.rs $@
	cp build/reads-test-src/selector/mod.rs $(@D)/selector/mod.rs
	cat reads/checks.rs >> $(@D)/value.rs
$(ADAPTIVE_TESTS): build/adaptive-%-test: build/adaptive-test-src/checks.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(ADAPTIVE_CFG) $(ADAPTIVE_FLAGS_$*) --test $< -o $@
build/adaptive-maps-src/framework.rs: build/adaptive-src/framework.rs tools/segments_mapped_source.py segments/maps.rs
	$(PYTHON) tools/segments_mapped_source.py adaptive
$(ADAPTIVE_MAPS): build/adaptive-%-maps: build/adaptive-maps-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(ADAPTIVE_CFG) $(ADAPTIVE_FLAGS_$*) $< -o $@

.PHONY: adaptive test-adaptive test-adaptive-spec test-adaptive-timed-spec test-adaptive-rust test-adaptive-maps bench-adaptive
adaptive: $(ADAPTIVE_RUN) $(ADAPTIVE_PROBES) build/units-loops-run build/chroma-pairs-run build/units-loops-probe build/chroma-pairs-probe
test-adaptive: adaptive build/framework-stock
	$(PYTHON) tools/adaptive_bench.py
test-adaptive-spec: $(ADAPTIVE_SPEC) build/chroma-pairs-spec
	$(PYTHON) tools/adaptive_spec.py
test-adaptive-timed-spec: $(ADAPTIVE_TIMED) build/chroma-pairs-timed
	$(PYTHON) tools/adaptive_spec.py --timed
test-adaptive-rust: $(ADAPTIVE_TESTS)
	set -e; for test in $^; do $$test -q; done
test-adaptive-maps: $(ADAPTIVE_MAPS) build/units-loops-maps build/chroma-pairs-maps $(ADAPTIVE_RUN) build/units-loops-run build/chroma-pairs-run
	$(PYTHON) tools/adaptive_maps.py
bench-adaptive: $(ADAPTIVE_RUN) build/units-loops-run build/chroma-pairs-run build/audit-stock
	$(PYTHON) tools/adaptive_bench.py --bench $(BENCH_ARGS)
.PHONY: test-adaptive-matrix
test-adaptive-matrix: adaptive build/framework-stock
	$(PYTHON) tools/adaptive_matrix.py

# Keep the allocator observer out of the timing builds.
ADAPTIVE_METERS := $(ADAPTIVE_RUN:-run=-meter)
build/audit-adaptive-meter-src/framework.rs: build/adaptive-src/framework.rs tools/audit_source.py audit/traffic.rs
	$(PYTHON) tools/audit_source.py adaptive meter
$(ADAPTIVE_METERS): build/adaptive-%-meter: build/audit-adaptive-meter-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(ADAPTIVE_CFG) $(ADAPTIVE_FLAGS_$*) $< -o $@
.PHONY: test-adaptive-traffic
test-adaptive-traffic: $(ADAPTIVE_METERS) build/units-loops-meter build/chroma-pairs-meter build/framework-stock
	$(PYTHON) tools/adaptive_traffic.py
