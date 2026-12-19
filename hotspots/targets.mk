HOTSPOTS_OBSERVERS := $(foreach v,current dimensions,$(foreach kind,stack meter,build/audit-$(v)-$(kind)))
build/audit-dimensions-stack build/audit-dimensions-meter: build/audit-dimensions-%: build/dimensions-src/framework.rs tools/audit_source.py audit/traffic.rs audit/targets.mk build/function-lib/libfunctions.rlib
	$(PYTHON) tools/audit_source.py dimensions $*
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(AUDIT_FLAGS) $(if $(findstring stack,$*),-Cforce-frame-pointers=yes) $@-src/framework.rs -o $@

.PHONY: hotspots test-hotspots bench-hotspots
hotspots: $(HOTSPOTS_OBSERVERS) build/directory-run build/dimensions-single-run build/audit-stock
test-hotspots: hotspots
	$(PYTHON) tools/hotspots.py
bench-hotspots: hotspots
	$(PYTHON) tools/hotspots.py --bench $(BENCH_ARGS)

build/hotspots-selectors: build/dimensions-src/framework.rs tools/hotspots_selectors.py build/function-lib/libfunctions.rlib
	$(PYTHON) tools/hotspots_selectors.py --instrument
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort build/hotspots-selectors-src/framework.rs -o $@

.PHONY: test-hotspots-selectors
test-hotspots-selectors: build/hotspots-selectors build/dimensions-single-run
	$(PYTHON) tools/hotspots_selectors.py
