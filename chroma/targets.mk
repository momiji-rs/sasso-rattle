CHROMA_CFG := $(UNITS_CFG)
CHROMA_MODES := fixed single pairs
CHROMA_FLAGS_single := --cfg refresh_colors
CHROMA_FLAGS_pairs := --cfg refresh_colors --cfg color_pairs
CHROMA_RUN := $(foreach m,$(CHROMA_MODES),build/chroma-$(m)-run)
CHROMA_PROBES := $(CHROMA_RUN:-run=-probe)

build/chroma-probe-src/framework.rs: build/chroma-src/framework.rs tools/chroma_probe.py
	$(PYTHON) tools/chroma_probe.py
$(CHROMA_PROBES): build/chroma-%-probe: build/chroma-probe-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort --cfg chroma_counts $(CHROMA_CFG) $(CHROMA_FLAGS_$*) $< -o $@

CHROMA_SPEC := $(CHROMA_RUN:-run=-spec)
CHROMA_TIMED := $(CHROMA_RUN:-run=-timed)
CHROMA_TESTS := $(CHROMA_RUN:-run=-test)
CHROMA_MAPS := $(CHROMA_RUN:-run=-maps)
build/chroma-src/framework.rs: build/units-src/framework.rs tools/chroma_source.py chroma/guard.rs
	$(PYTHON) tools/chroma_source.py
$(CHROMA_RUN): build/chroma-%-run: build/chroma-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(CHROMA_CFG) $(CHROMA_FLAGS_$*) $< -o $@
build/chroma-src/spec.rs: build/chroma-src/framework.rs build/reads-src/spec.rs
	cmp $< build/reads-src/framework.rs
	cp build/reads-src/spec.rs $@
$(CHROMA_SPEC): build/chroma-%-spec: build/chroma-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O $(CHROMA_CFG) $(CHROMA_FLAGS_$*) $< -o $@
$(CHROMA_TIMED): build/chroma-%-timed: build/chroma-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(CHROMA_CFG) $(CHROMA_FLAGS_$*) $< -o $@
build/chroma-test-src/checks.rs: build/chroma-src/framework.rs build/reads-test-src/checks.rs
	mkdir -p $(@D)
	cp -R build/chroma-src/. $(@D)
	cp build/reads-test-src/checks.rs $@
	cp build/reads-test-src/selector/mod.rs $(@D)/selector/mod.rs
	cat reads/checks.rs >> $(@D)/value.rs
$(CHROMA_TESTS): build/chroma-%-test: build/chroma-test-src/checks.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(CHROMA_CFG) $(CHROMA_FLAGS_$*) --test $< -o $@
build/chroma-maps-src/framework.rs: build/chroma-src/framework.rs tools/segments_mapped_source.py segments/maps.rs
	$(PYTHON) tools/segments_mapped_source.py chroma
$(CHROMA_MAPS): build/chroma-%-maps: build/chroma-maps-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(CHROMA_CFG) $(CHROMA_FLAGS_$*) $< -o $@

.PHONY: chroma test-chroma test-chroma-spec test-chroma-timed-spec test-chroma-rust test-chroma-maps bench-chroma
chroma: $(CHROMA_RUN) $(CHROMA_PROBES) build/units-loops-run build/units-loops-probe
test-chroma: chroma build/framework-stock
	$(PYTHON) tools/chroma_bench.py
test-chroma-spec: $(CHROMA_SPEC) build/units-loops-spec
	$(PYTHON) tools/chroma_spec.py
test-chroma-timed-spec: $(CHROMA_TIMED) build/units-loops-timed
	$(PYTHON) tools/chroma_spec.py --timed
test-chroma-rust: $(CHROMA_TESTS)
	set -e; for test in $^; do $$test -q; done
test-chroma-maps: $(CHROMA_MAPS) build/units-loops-maps $(CHROMA_RUN) build/units-loops-run
	$(PYTHON) tools/chroma_maps.py
bench-chroma: $(CHROMA_RUN) build/units-loops-run build/audit-stock
	$(PYTHON) tools/chroma_bench.py --bench $(BENCH_ARGS)
.PHONY: test-chroma-matrix
test-chroma-matrix: chroma build/framework-stock
	$(PYTHON) tools/chroma_matrix.py

# Keep the allocator observer out of the timing builds.
CHROMA_METERS := $(CHROMA_RUN:-run=-meter)
build/audit-chroma-meter-src/framework.rs: build/chroma-src/framework.rs tools/audit_source.py audit/traffic.rs
	$(PYTHON) tools/audit_source.py chroma meter
build/audit-units-meter-src/framework.rs: build/units-src/framework.rs tools/audit_source.py audit/traffic.rs
	$(PYTHON) tools/audit_source.py units meter
$(CHROMA_METERS): build/chroma-%-meter: build/audit-chroma-meter-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(CHROMA_CFG) $(CHROMA_FLAGS_$*) $< -o $@
build/units-loops-meter: build/audit-units-meter-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(UNITS_CFG) $< -o $@
.PHONY: test-chroma-traffic
test-chroma-traffic: $(CHROMA_METERS) build/units-loops-meter build/framework-stock
	$(PYTHON) tools/chroma_traffic.py
