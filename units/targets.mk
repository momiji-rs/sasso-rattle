UNITS_CFG := $(CHAINS_CFG)
UNITS_MODES := loops reuse both
UNITS_FLAGS_loops :=
UNITS_FLAGS_reuse := --cfg reuse_loops
UNITS_FLAGS_both := --cfg reuse_loops --cfg kernel_cache
UNITS_RUN := $(foreach m,$(UNITS_MODES),build/units-$(m)-run)
UNITS_PROBES := $(UNITS_RUN:-run=-probe) build/units-joined-probe

build/units-joined-probe-src/framework.rs: build/chains-src/framework.rs
$(UNITS_RUN:-run=-probe-src/framework.rs): build/units-%-probe-src/framework.rs: build/units-src/framework.rs
$(UNITS_PROBES:-probe=-probe-src/framework.rs): build/units-%-probe-src/framework.rs: tools/units_probe.py units/trace.rs
	$(PYTHON) tools/units_probe.py $*
$(UNITS_PROBES): build/units-%-probe: build/units-%-probe-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort --cfg units_counts $(UNITS_CFG) $(UNITS_FLAGS_$*) $< -o $@

UNITS_SPEC := $(UNITS_RUN:-run=-spec)
UNITS_TIMED := $(UNITS_RUN:-run=-timed)
UNITS_TESTS := $(UNITS_RUN:-run=-test)
UNITS_MAPS := $(UNITS_RUN:-run=-maps)
build/units-src/framework.rs: build/chains-src/framework.rs tools/units_source.py units/flow.rs units/cache.rs
	$(PYTHON) tools/units_source.py
$(UNITS_RUN): build/units-%-run: build/units-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(UNITS_CFG) $(UNITS_FLAGS_$*) $< -o $@
build/units-src/spec.rs: build/units-src/framework.rs build/reads-src/spec.rs
	cmp $< build/reads-src/framework.rs
	cp build/reads-src/spec.rs $@
$(UNITS_SPEC): build/units-%-spec: build/units-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O $(UNITS_CFG) $(UNITS_FLAGS_$*) $< -o $@
$(UNITS_TIMED): build/units-%-timed: build/units-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(UNITS_CFG) $(UNITS_FLAGS_$*) $< -o $@
build/units-test-src/checks.rs: build/units-src/framework.rs build/reads-test-src/checks.rs
	mkdir -p $(@D)
	cp -R build/units-src/. $(@D)
	cp build/reads-test-src/checks.rs $@
	cp build/reads-test-src/selector/mod.rs $(@D)/selector/mod.rs
	cat reads/checks.rs >> $(@D)/value.rs
$(UNITS_TESTS): build/units-%-test: build/units-test-src/checks.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(UNITS_CFG) $(UNITS_FLAGS_$*) --test $< -o $@
build/units-maps-src/framework.rs: build/units-src/framework.rs tools/segments_mapped_source.py segments/maps.rs
	$(PYTHON) tools/segments_mapped_source.py units
$(UNITS_MAPS): build/units-%-maps: build/units-maps-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(UNITS_CFG) $(UNITS_FLAGS_$*) $< -o $@

.PHONY: units test-units test-units-spec test-units-timed-spec test-units-rust test-units-maps bench-units
units: $(UNITS_RUN) $(UNITS_PROBES) build/chains-joined-run
test-units: units build/framework-stock
	$(PYTHON) tools/units_bench.py
test-units-spec: $(UNITS_SPEC) build/chains-joined-spec
	$(PYTHON) tools/units_spec.py
test-units-timed-spec: $(UNITS_TIMED) build/chains-joined-timed
	$(PYTHON) tools/units_spec.py --timed
test-units-rust: $(UNITS_TESTS)
	set -e; for test in $^; do $$test -q; done
test-units-maps: $(UNITS_MAPS) build/chains-joined-maps $(UNITS_RUN) build/chains-joined-run
	$(PYTHON) tools/units_maps.py
bench-units: $(UNITS_RUN) build/chains-joined-run build/audit-stock
	$(PYTHON) tools/units_bench.py --bench $(BENCH_ARGS)
.PHONY: test-units-matrix
test-units-matrix: units build/framework-stock
	$(PYTHON) tools/units_matrix.py

build/units-colors-src/framework.rs: build/units-src/framework.rs tools/units_colors.py units/colors.rs
	$(PYTHON) tools/units_colors.py --instrument
build/units-colors: build/units-colors-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(UNITS_CFG) $< -o $@
.PHONY: test-units-colors
test-units-colors: build/units-colors build/framework-stock
	$(PYTHON) tools/units_colors.py
