CALLCOST_CFG := $(READS_CFG) $(READS_FLAGS_cold)
build/audit-reads-meter-src/framework.rs: build/reads-src/framework.rs tools/audit_source.py audit/traffic.rs
	$(PYTHON) tools/audit_source.py reads meter
build/callcost-reads-probe: build/audit-reads-meter-src/framework.rs tools/callcost_probe.py tools/reads_phases.py callcost/observer.rs reads/probe.rs values/census.rs build/function-lib/libfunctions.rlib
	$(PYTHON) tools/callcost_probe.py reads
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(CALLCOST_CFG) build/callcost-reads-phase-src/framework.rs -o $@

CALLCOST_MODES := move reuse
CALLCOST_FLAGS_reuse := --cfg set_reuse
CALLCOST_RUN := $(foreach m,$(CALLCOST_MODES),build/callcost-$(m)-run)
CALLCOST_PROBES := $(CALLCOST_RUN:-run=-probe)
CALLCOST_METERS := $(CALLCOST_RUN:-run=-meter)
CALLCOST_SPEC := $(CALLCOST_RUN:-run=-spec)
CALLCOST_TIMED := $(CALLCOST_RUN:-run=-timed)
CALLCOST_TESTS := $(CALLCOST_RUN:-run=-test)
CALLCOST_MAPS := $(CALLCOST_RUN:-run=-maps)

build/callcost-src/framework.rs: build/reads-src/framework.rs tools/callcost_source.py callcost/insert.rs callcost/update.rs
	$(PYTHON) tools/callcost_source.py
build/audit-callcost-meter-src/framework.rs: build/callcost-src/framework.rs tools/audit_source.py audit/traffic.rs
	$(PYTHON) tools/audit_source.py callcost meter
build/callcost-callcost-phase-src/framework.rs: build/audit-callcost-meter-src/framework.rs tools/callcost_probe.py tools/reads_phases.py callcost/observer.rs reads/probe.rs values/census.rs
	$(PYTHON) tools/callcost_probe.py callcost
$(CALLCOST_PROBES): build/callcost-%-probe: build/callcost-callcost-phase-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(CALLCOST_CFG) $(CALLCOST_FLAGS_$*) --cfg cost_counts $< -o $@
build/callcost-reads-meter: build/audit-reads-meter-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(CALLCOST_CFG) $< -o $@
$(CALLCOST_METERS): build/callcost-%-meter: build/audit-callcost-meter-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(CALLCOST_CFG) $(CALLCOST_FLAGS_$*) $< -o $@
$(CALLCOST_RUN): build/callcost-%-run: build/callcost-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(CALLCOST_CFG) $(CALLCOST_FLAGS_$*) $< -o $@
build/callcost-src/spec.rs: build/callcost-src/framework.rs build/reads-src/spec.rs
	cmp $< build/reads-src/framework.rs
	cp build/reads-src/spec.rs $@
$(CALLCOST_SPEC): build/callcost-%-spec: build/callcost-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O $(CALLCOST_CFG) $(CALLCOST_FLAGS_$*) $< -o $@
$(CALLCOST_TIMED): build/callcost-%-timed: build/callcost-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(CALLCOST_CFG) $(CALLCOST_FLAGS_$*) $< -o $@
build/callcost-test-src/checks.rs: build/callcost-src/framework.rs build/reads-test-src/checks.rs
	mkdir -p $(@D)
	cp -R build/callcost-src/. $(@D)
	cp build/reads-test-src/checks.rs $@
	cp build/reads-test-src/selector/mod.rs $(@D)/selector/mod.rs
	cat reads/checks.rs >> $(@D)/value.rs
$(CALLCOST_TESTS): build/callcost-%-test: build/callcost-test-src/checks.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(CALLCOST_CFG) $(CALLCOST_FLAGS_$*) --test $< -o $@
build/callcost-maps-src/framework.rs: build/callcost-src/framework.rs tools/segments_mapped_source.py segments/maps.rs
	$(PYTHON) tools/segments_mapped_source.py callcost
$(CALLCOST_MAPS): build/callcost-%-maps: build/callcost-maps-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(CALLCOST_CFG) $(CALLCOST_FLAGS_$*) $< -o $@

.PHONY: callcost test-callcost test-callcost-spec test-callcost-timed-spec test-callcost-units test-callcost-maps bench-callcost
callcost: $(CALLCOST_RUN) $(CALLCOST_PROBES) $(CALLCOST_METERS) build/reads-cold-run build/callcost-reads-probe build/callcost-reads-meter
test-callcost: callcost build/framework-stock
	$(PYTHON) tools/callcost_bench.py
test-callcost-spec: $(CALLCOST_SPEC) build/reads-cold-spec
	$(PYTHON) tools/callcost_spec.py
test-callcost-timed-spec: $(CALLCOST_TIMED) build/reads-cold-timed
	$(PYTHON) tools/callcost_spec.py --timed
test-callcost-units: $(CALLCOST_TESTS)
	set -e; for test in $^; do $$test -q; done
test-callcost-maps: $(CALLCOST_MAPS) build/reads-cold-maps $(CALLCOST_RUN) build/reads-cold-run
	$(PYTHON) tools/callcost_maps.py
bench-callcost: $(CALLCOST_RUN) build/reads-cold-run build/audit-stock
	$(PYTHON) tools/callcost_bench.py --bench $(BENCH_ARGS)

build/callcost-owners-probe: build/callcost-callcost-phase-src/framework.rs tools/callcost_owners.py build/function-lib/libfunctions.rlib
	$(PYTHON) tools/callcost_owners.py --instrument
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(CALLCOST_CFG) $(CALLCOST_FLAGS_reuse) --cfg cost_counts build/callcost-owners-src/framework.rs -o $@
.PHONY: test-callcost-owners
test-callcost-owners: test-callcost build/callcost-owners-probe
	$(PYTHON) tools/callcost_owners.py

build/callcost-detach-probe: build/callcost-callcost-phase-src/framework.rs tools/callcost_detach.py build/function-lib/libfunctions.rlib
	$(PYTHON) tools/callcost_detach.py --instrument
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(CALLCOST_CFG) $(CALLCOST_FLAGS_reuse) --cfg cost_counts build/callcost-detach-src/framework.rs -o $@
.PHONY: test-callcost-detach
test-callcost-detach: test-callcost build/callcost-detach-probe
	$(PYTHON) tools/callcost_detach.py
