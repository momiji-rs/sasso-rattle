READS_CFG := $(COVERAGE_CFG)
build/reads-coverage-names-probe: build/coverage-names-src/framework.rs tools/reads_probe.py reads/probe.rs values/census.rs build/function-lib/libfunctions.rlib
	$(PYTHON) tools/reads_probe.py coverage-names
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(READS_CFG) $@-src/framework.rs -o $@

READS_MODES := project cold text
READS_FLAGS_cold := --cfg read_cold
READS_FLAGS_text := $(READS_FLAGS_cold) --cfg read_text
READS_RUN := $(foreach m,$(READS_MODES),build/reads-$(m)-run)
READS_PROBES := $(READS_RUN:-run=-probe)
READS_SPEC := $(READS_RUN:-run=-spec)
READS_TIMED := $(READS_RUN:-run=-timed)
READS_TESTS := $(READS_RUN:-run=-test)
READS_MAPS := $(READS_RUN:-run=-maps)

build/reads-src/framework.rs: build/coverage-names-src/framework.rs tools/reads_source.py reads/value.rs reads/interpolation.rs
	$(PYTHON) tools/reads_source.py
$(READS_RUN): build/reads-%-run: build/reads-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(READS_CFG) $(READS_FLAGS_$*) $< -o $@
build/reads-probe-src/framework.rs: build/reads-src/framework.rs tools/reads_probe.py reads/probe.rs values/census.rs
	$(PYTHON) tools/reads_probe.py reads
$(READS_PROBES): build/reads-%-probe: build/reads-probe-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(READS_CFG) $(READS_FLAGS_$*) --cfg read_counts $< -o $@
build/reads-src/spec.rs: build/reads-src/framework.rs build/coverage-names-src/spec.rs
	cmp $< build/coverage-names-src/framework.rs
	cp build/coverage-names-src/spec.rs $@
$(READS_SPEC): build/reads-%-spec: build/reads-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O $(READS_CFG) $(READS_FLAGS_$*) $< -o $@
$(READS_TIMED): build/reads-%-timed: build/reads-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(READS_CFG) $(READS_FLAGS_$*) $< -o $@
.PHONY: reads
reads: $(READS_RUN) $(READS_PROBES) build/coverage-names-run build/reads-coverage-names-probe

build/reads-test-src/checks.rs: build/reads-src/framework.rs build/leaf-test-src/checks.rs reads/checks.rs coverage/checks.rs coverage/name_checks.rs lists/checks.rs segments/checks.rs prune/checks.rs
	mkdir -p $(@D)
	cp -R build/reads-src/. $(@D)
	cp build/leaf-test-src/checks.rs $@
	cat lists/checks.rs segments/checks.rs prune/checks.rs coverage/checks.rs coverage/name_checks.rs >> $(@D)/selector/mod.rs
	cat reads/checks.rs >> $(@D)/value.rs
$(READS_TESTS): build/reads-%-test: build/reads-test-src/checks.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(READS_CFG) $(READS_FLAGS_$*) --test $< -o $@
build/reads-maps-src/framework.rs: build/reads-src/framework.rs tools/segments_mapped_source.py segments/maps.rs
	$(PYTHON) tools/segments_mapped_source.py reads
$(READS_MAPS): build/reads-%-maps: build/reads-maps-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(READS_CFG) $(READS_FLAGS_$*) $< -o $@

.PHONY: test-reads test-reads-spec test-reads-timed-spec test-reads-units test-reads-maps bench-reads
test-reads: reads build/framework-stock
	$(PYTHON) tools/reads_bench.py
test-reads-spec: $(READS_SPEC) build/coverage-names-spec
	$(PYTHON) tools/reads_spec.py
test-reads-timed-spec: $(READS_TIMED) build/coverage-names-timed
	$(PYTHON) tools/reads_spec.py --timed
test-reads-units: $(READS_TESTS)
	set -e; for test in $^; do $$test -q; done
test-reads-maps: $(READS_MAPS) build/coverage-names-maps $(READS_RUN) build/coverage-names-run
	$(PYTHON) tools/reads_maps.py
bench-reads: $(READS_RUN) build/coverage-names-run build/audit-stock
	$(PYTHON) tools/reads_bench.py --bench $(BENCH_ARGS)

build/reads-sharing-probe: build/reads-probe-src/framework.rs tools/reads_sharing.py build/function-lib/libfunctions.rlib
	$(PYTHON) tools/reads_sharing.py --instrument
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(READS_CFG) $(READS_FLAGS_text) --cfg read_counts build/reads-sharing-src/framework.rs -o $@
.PHONY: test-reads-sharing
test-reads-sharing: build/reads-sharing-probe build/coverage-names-run
	$(PYTHON) tools/reads_sharing.py

build/reads-phase: build/audit-coverage-names-meter-src/framework.rs tools/reads_phases.py reads/probe.rs values/census.rs build/function-lib/libfunctions.rlib
	$(PYTHON) tools/reads_phases.py --instrument
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(READS_CFG) build/reads-phase-src/framework.rs -o $@
.PHONY: test-reads-phases
test-reads-phases: build/reads-phase build/coverage-names-run
	$(PYTHON) tools/reads_phases.py
