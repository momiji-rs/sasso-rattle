PASSARGS_CFG := $(CALLCOST_CFG)
build/passargs-cold-probe: build/audit-reads-meter-src/framework.rs tools/passargs_probe.py tools/reads_phases.py passargs/observer.rs reads/probe.rs values/census.rs build/function-lib/libfunctions.rlib
	$(PYTHON) tools/passargs_probe.py reads
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(PASSARGS_CFG) build/passargs-reads-phase-src/framework.rs -o $@

PASSARGS_MODES := views member
PASSARGS_FLAGS_member := --cfg pass_member
PASSARGS_RUN := $(foreach m,$(PASSARGS_MODES),build/passargs-$(m)-run)
PASSARGS_PROBES := $(PASSARGS_RUN:-run=-probe)
PASSARGS_METERS := $(PASSARGS_RUN:-run=-meter)
PASSARGS_SPEC := $(PASSARGS_RUN:-run=-spec)
PASSARGS_TIMED := $(PASSARGS_RUN:-run=-timed)
PASSARGS_TESTS := $(PASSARGS_RUN:-run=-test)
PASSARGS_MAPS := $(PASSARGS_RUN:-run=-maps)

build/passargs-src/framework.rs: build/reads-src/framework.rs tools/passargs_source.py passargs/gather.rs passargs/member.rs
	$(PYTHON) tools/passargs_source.py
build/audit-passargs-meter-src/framework.rs: build/passargs-src/framework.rs tools/audit_source.py audit/traffic.rs
	$(PYTHON) tools/audit_source.py passargs meter
build/passargs-passargs-phase-src/framework.rs: build/audit-passargs-meter-src/framework.rs tools/passargs_probe.py tools/reads_phases.py passargs/observer.rs reads/probe.rs values/census.rs
	$(PYTHON) tools/passargs_probe.py passargs
$(PASSARGS_PROBES): build/passargs-%-probe: build/passargs-passargs-phase-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(PASSARGS_CFG) $(PASSARGS_FLAGS_$*) --cfg cost_counts $< -o $@
$(PASSARGS_METERS): build/passargs-%-meter: build/audit-passargs-meter-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(PASSARGS_CFG) $(PASSARGS_FLAGS_$*) $< -o $@
$(PASSARGS_RUN): build/passargs-%-run: build/passargs-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(PASSARGS_CFG) $(PASSARGS_FLAGS_$*) $< -o $@
build/passargs-src/spec.rs: build/passargs-src/framework.rs build/reads-src/spec.rs
	cmp $< build/reads-src/framework.rs
	cp build/reads-src/spec.rs $@
$(PASSARGS_SPEC): build/passargs-%-spec: build/passargs-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O $(PASSARGS_CFG) $(PASSARGS_FLAGS_$*) $< -o $@
$(PASSARGS_TIMED): build/passargs-%-timed: build/passargs-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(PASSARGS_CFG) $(PASSARGS_FLAGS_$*) $< -o $@
build/passargs-test-src/checks.rs: build/passargs-src/framework.rs build/reads-test-src/checks.rs
	mkdir -p $(@D)
	cp -R build/passargs-src/. $(@D)
	cp build/reads-test-src/checks.rs $@
	cp build/reads-test-src/selector/mod.rs $(@D)/selector/mod.rs
	cat reads/checks.rs >> $(@D)/value.rs
$(PASSARGS_TESTS): build/passargs-%-test: build/passargs-test-src/checks.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(PASSARGS_CFG) $(PASSARGS_FLAGS_$*) --test $< -o $@
build/passargs-maps-src/framework.rs: build/passargs-src/framework.rs tools/segments_mapped_source.py segments/maps.rs
	$(PYTHON) tools/segments_mapped_source.py passargs
$(PASSARGS_MAPS): build/passargs-%-maps: build/passargs-maps-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(PASSARGS_CFG) $(PASSARGS_FLAGS_$*) $< -o $@

.PHONY: passargs test-passargs test-passargs-spec test-passargs-timed-spec test-passargs-units test-passargs-maps bench-passargs
passargs: $(PASSARGS_RUN) $(PASSARGS_PROBES) $(PASSARGS_METERS) build/reads-cold-run build/passargs-cold-probe build/callcost-reads-meter
test-passargs: passargs build/framework-stock
	$(PYTHON) tools/passargs_bench.py
test-passargs-spec: $(PASSARGS_SPEC) build/reads-cold-spec
	$(PYTHON) tools/passargs_spec.py
test-passargs-timed-spec: $(PASSARGS_TIMED) build/reads-cold-timed
	$(PYTHON) tools/passargs_spec.py --timed
test-passargs-units: $(PASSARGS_TESTS)
	set -e; for test in $^; do $$test -q; done
test-passargs-maps: $(PASSARGS_MAPS) build/reads-cold-maps $(PASSARGS_RUN) build/reads-cold-run
	$(PYTHON) tools/passargs_maps.py
bench-passargs: $(PASSARGS_RUN) build/reads-cold-run build/audit-stock
	$(PYTHON) tools/passargs_bench.py --bench $(BENCH_ARGS)
