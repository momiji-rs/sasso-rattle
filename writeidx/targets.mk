WRITEIDX_CFG := $(CALLCOST_CFG) $(CALLCOST_FLAGS_reuse)
WRITEIDX_MODES := detach index
WRITEIDX_FLAGS_index := --cfg write_index
WRITEIDX_RUN := $(foreach m,$(WRITEIDX_MODES),build/writeidx-$(m)-run)
WRITEIDX_PROBES := $(WRITEIDX_RUN:-run=-probe)
WRITEIDX_METERS := $(WRITEIDX_RUN:-run=-meter)
WRITEIDX_SPEC := $(WRITEIDX_RUN:-run=-spec)
WRITEIDX_TIMED := $(WRITEIDX_RUN:-run=-timed)
WRITEIDX_TESTS := $(WRITEIDX_RUN:-run=-test)
WRITEIDX_MAPS := $(WRITEIDX_RUN:-run=-maps)

build/writeidx-src/framework.rs: build/callcost-src/framework.rs tools/writeidx_source.py writeidx/insert.rs
	$(PYTHON) tools/writeidx_source.py
build/audit-writeidx-meter-src/framework.rs: build/writeidx-src/framework.rs tools/audit_source.py audit/traffic.rs
	$(PYTHON) tools/audit_source.py writeidx meter
build/callcost-writeidx-phase-src/framework.rs: build/audit-writeidx-meter-src/framework.rs tools/callcost_probe.py tools/reads_phases.py callcost/observer.rs reads/probe.rs values/census.rs
	$(PYTHON) tools/callcost_probe.py writeidx
$(WRITEIDX_PROBES): build/writeidx-%-probe: build/callcost-writeidx-phase-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(WRITEIDX_CFG) $(WRITEIDX_FLAGS_$*) --cfg cost_counts $< -o $@
$(WRITEIDX_METERS): build/writeidx-%-meter: build/audit-writeidx-meter-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(WRITEIDX_CFG) $(WRITEIDX_FLAGS_$*) $< -o $@
$(WRITEIDX_RUN): build/writeidx-%-run: build/writeidx-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(WRITEIDX_CFG) $(WRITEIDX_FLAGS_$*) $< -o $@
build/writeidx-src/spec.rs: build/writeidx-src/framework.rs build/reads-src/spec.rs
	cmp $< build/reads-src/framework.rs
	cp build/reads-src/spec.rs $@
$(WRITEIDX_SPEC): build/writeidx-%-spec: build/writeidx-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O $(WRITEIDX_CFG) $(WRITEIDX_FLAGS_$*) $< -o $@
$(WRITEIDX_TIMED): build/writeidx-%-timed: build/writeidx-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(WRITEIDX_CFG) $(WRITEIDX_FLAGS_$*) $< -o $@
build/writeidx-test-src/checks.rs: build/writeidx-src/framework.rs build/reads-test-src/checks.rs
	mkdir -p $(@D)
	cp -R build/writeidx-src/. $(@D)
	cp build/reads-test-src/checks.rs $@
	cp build/reads-test-src/selector/mod.rs $(@D)/selector/mod.rs
	cat reads/checks.rs >> $(@D)/value.rs
$(WRITEIDX_TESTS): build/writeidx-%-test: build/writeidx-test-src/checks.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(WRITEIDX_CFG) $(WRITEIDX_FLAGS_$*) --test $< -o $@
build/writeidx-maps-src/framework.rs: build/writeidx-src/framework.rs tools/segments_mapped_source.py segments/maps.rs
	$(PYTHON) tools/segments_mapped_source.py writeidx
$(WRITEIDX_MAPS): build/writeidx-%-maps: build/writeidx-maps-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(WRITEIDX_CFG) $(WRITEIDX_FLAGS_$*) $< -o $@

.PHONY: writeidx test-writeidx test-writeidx-spec test-writeidx-timed-spec test-writeidx-units test-writeidx-maps bench-writeidx
writeidx: $(WRITEIDX_RUN) $(WRITEIDX_PROBES) $(WRITEIDX_METERS) build/reads-cold-run build/callcost-reads-probe build/callcost-reads-meter build/callcost-reuse-run build/callcost-reuse-probe build/callcost-reuse-meter
test-writeidx: writeidx build/framework-stock
	$(PYTHON) tools/writeidx_bench.py
test-writeidx-spec: $(WRITEIDX_SPEC) build/reads-cold-spec
	$(PYTHON) tools/writeidx_spec.py
test-writeidx-timed-spec: $(WRITEIDX_TIMED) build/reads-cold-timed
	$(PYTHON) tools/writeidx_spec.py --timed
test-writeidx-units: $(WRITEIDX_TESTS)
	set -e; for test in $^; do $$test -q; done
test-writeidx-maps: $(WRITEIDX_MAPS) build/reads-cold-maps build/callcost-reuse-maps build/callcost-reuse-run $(WRITEIDX_RUN) build/reads-cold-run
	$(PYTHON) tools/writeidx_maps.py
bench-writeidx: $(WRITEIDX_RUN) build/callcost-reuse-run build/reads-cold-run build/audit-stock
	$(PYTHON) tools/writeidx_bench.py --bench $(BENCH_ARGS)

.PHONY: test-writeidx-sequences
test-writeidx-sequences: $(WRITEIDX_RUN) build/reads-cold-run build/callcost-reuse-run build/framework-stock
	$(PYTHON) tools/writeidx_sequences.py
