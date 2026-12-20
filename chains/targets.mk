CHAINS_CFG := $(WRITEIDX_CFG) $(WRITEIDX_FLAGS_index)
CHAINS_MODES := joined resume
CHAINS_FLAGS_resume := --cfg resume_slots
CHAINS_RUN := $(foreach m,$(CHAINS_MODES),build/chains-$(m)-run)
CHAINS_PROBES := $(CHAINS_RUN:-run=-probe)
CHAINS_METERS := $(CHAINS_RUN:-run=-meter)
CHAINS_SPEC := $(CHAINS_RUN:-run=-spec)
CHAINS_TIMED := $(CHAINS_RUN:-run=-timed)
CHAINS_TESTS := $(CHAINS_RUN:-run=-test)
CHAINS_MAPS := $(CHAINS_RUN:-run=-maps)

build/chains-src/framework.rs: build/writeidx-src/framework.rs build/passargs-src/framework.rs tools/chains_source.py chains/epoch.rs
	$(PYTHON) tools/chains_source.py
build/audit-chains-meter-src/framework.rs: build/chains-src/framework.rs tools/audit_source.py audit/traffic.rs
	$(PYTHON) tools/audit_source.py chains meter
build/chains-phase-src/framework.rs: build/audit-chains-meter-src/framework.rs tools/chains_probe.py tools/reads_phases.py reads/probe.rs values/census.rs
	$(PYTHON) tools/chains_probe.py
$(CHAINS_PROBES): build/chains-%-probe: build/chains-phase-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(CHAINS_CFG) $(CHAINS_FLAGS_$*) $< -o $@
$(CHAINS_METERS): build/chains-%-meter: build/audit-chains-meter-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(CHAINS_CFG) $(CHAINS_FLAGS_$*) $< -o $@
$(CHAINS_RUN): build/chains-%-run: build/chains-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(CHAINS_CFG) $(CHAINS_FLAGS_$*) $< -o $@
build/chains-src/spec.rs: build/chains-src/framework.rs build/reads-src/spec.rs
	cmp $< build/reads-src/framework.rs
	cp build/reads-src/spec.rs $@
$(CHAINS_SPEC): build/chains-%-spec: build/chains-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O $(CHAINS_CFG) $(CHAINS_FLAGS_$*) $< -o $@
$(CHAINS_TIMED): build/chains-%-timed: build/chains-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(CHAINS_CFG) $(CHAINS_FLAGS_$*) $< -o $@
build/chains-test-src/checks.rs: build/chains-src/framework.rs build/reads-test-src/checks.rs
	mkdir -p $(@D)
	cp -R build/chains-src/. $(@D)
	cp build/reads-test-src/checks.rs $@
	cp build/reads-test-src/selector/mod.rs $(@D)/selector/mod.rs
	cat reads/checks.rs >> $(@D)/value.rs
$(CHAINS_TESTS): build/chains-%-test: build/chains-test-src/checks.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(CHAINS_CFG) $(CHAINS_FLAGS_$*) --test $< -o $@
build/chains-maps-src/framework.rs: build/chains-src/framework.rs tools/segments_mapped_source.py segments/maps.rs
	$(PYTHON) tools/segments_mapped_source.py chains
$(CHAINS_MAPS): build/chains-%-maps: build/chains-maps-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(CHAINS_CFG) $(CHAINS_FLAGS_$*) $< -o $@

.PHONY: chains test-chains test-chains-spec test-chains-timed-spec test-chains-units test-chains-maps bench-chains
chains: $(CHAINS_RUN) $(CHAINS_PROBES) $(CHAINS_METERS) build/reads-cold-run build/writeidx-index-run build/passargs-views-run build/callcost-reads-meter build/writeidx-index-meter build/passargs-views-meter
test-chains: chains build/framework-stock
	$(PYTHON) tools/chains_bench.py
test-chains-spec: $(CHAINS_SPEC) build/reads-cold-spec
	$(PYTHON) tools/chains_spec.py
test-chains-timed-spec: $(CHAINS_TIMED) build/reads-cold-timed
	$(PYTHON) tools/chains_spec.py --timed
test-chains-units: $(CHAINS_TESTS)
	set -e; for test in $^; do $$test -q; done
test-chains-maps: $(CHAINS_MAPS) build/writeidx-index-maps build/passargs-views-maps build/writeidx-index-run build/passargs-views-run build/reads-cold-maps $(CHAINS_RUN) build/reads-cold-run
	$(PYTHON) tools/chains_maps.py
bench-chains: $(CHAINS_RUN) build/writeidx-index-run build/passargs-views-run build/reads-cold-run build/audit-stock
	$(PYTHON) tools/chains_bench.py --bench $(BENCH_ARGS)


build/chains-short-run: build/chains-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 $(CHAINS_CFG) $(CHAINS_FLAGS_resume) --cfg short_epoch $< -o $@
.PHONY: test-chains-stress
test-chains-stress: $(CHAINS_RUN) build/reads-cold-run build/chains-short-run build/framework-stock
	$(PYTHON) tools/chains_stress.py

build/audit-chains-stack-src/framework.rs: build/chains-src/framework.rs tools/audit_source.py
	$(PYTHON) tools/audit_source.py chains stack
build/chains-stack: build/audit-chains-stack-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(AUDIT_FLAGS) $(CHAINS_CFG) -Cforce-frame-pointers=yes $< -o $@
.PHONY: profile-chains
profile-chains: build/chains-stack build/framework-stock
	$(PYTHON) tools/chains_profile.py $(BENCH_ARGS)
