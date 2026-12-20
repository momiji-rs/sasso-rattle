TRUTH_CFG := $(CHAINS_CFG)
TRUTH_MODES := predicate group select
TRUTH_FLAGS_group := --cfg group_truth
TRUTH_FLAGS_select := --cfg group_truth --cfg select_left
TRUTH_RUN := $(foreach m,$(TRUTH_MODES),build/truth-$(m)-run)
TRUTH_PROBES := $(TRUTH_RUN:-run=-probe)
TRUTH_METERS := $(TRUTH_RUN:-run=-meter)
TRUTH_SPEC := $(TRUTH_RUN:-run=-spec)
TRUTH_TIMED := $(TRUTH_RUN:-run=-timed)
TRUTH_TESTS := $(TRUTH_RUN:-run=-test)
TRUTH_MAPS := $(TRUTH_RUN:-run=-maps)

build/truth-src/framework.rs: build/chains-src/framework.rs tools/truth_source.py truth/eval.rs
	$(PYTHON) tools/truth_source.py
build/audit-truth-meter-src/framework.rs: build/truth-src/framework.rs tools/audit_source.py audit/traffic.rs
	$(PYTHON) tools/audit_source.py truth meter
build/truth-phase-src/framework.rs: build/audit-truth-meter-src/framework.rs tools/truth_probe.py tools/reads_phases.py reads/probe.rs values/census.rs
	$(PYTHON) tools/truth_probe.py truth
$(TRUTH_PROBES): build/truth-%-probe: build/truth-phase-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort --cfg truth_counts $(TRUTH_CFG) $(TRUTH_FLAGS_$*) $< -o $@
$(TRUTH_METERS): build/truth-%-meter: build/audit-truth-meter-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(TRUTH_CFG) $(TRUTH_FLAGS_$*) $< -o $@
$(TRUTH_RUN): build/truth-%-run: build/truth-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(TRUTH_CFG) $(TRUTH_FLAGS_$*) $< -o $@
build/truth-src/spec.rs: build/truth-src/framework.rs build/reads-src/spec.rs
	cmp $< build/reads-src/framework.rs
	cp build/reads-src/spec.rs $@
$(TRUTH_SPEC): build/truth-%-spec: build/truth-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O $(TRUTH_CFG) $(TRUTH_FLAGS_$*) $< -o $@
$(TRUTH_TIMED): build/truth-%-timed: build/truth-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(TRUTH_CFG) $(TRUTH_FLAGS_$*) $< -o $@
build/truth-test-src/checks.rs: build/truth-src/framework.rs build/reads-test-src/checks.rs
	mkdir -p $(@D)
	cp -R build/truth-src/. $(@D)
	cp build/reads-test-src/checks.rs $@
	cp build/reads-test-src/selector/mod.rs $(@D)/selector/mod.rs
	cat reads/checks.rs >> $(@D)/value.rs
$(TRUTH_TESTS): build/truth-%-test: build/truth-test-src/checks.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(TRUTH_CFG) $(TRUTH_FLAGS_$*) --test $< -o $@
build/truth-maps-src/framework.rs: build/truth-src/framework.rs tools/segments_mapped_source.py segments/maps.rs
	$(PYTHON) tools/segments_mapped_source.py truth
$(TRUTH_MAPS): build/truth-%-maps: build/truth-maps-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(TRUTH_CFG) $(TRUTH_FLAGS_$*) $< -o $@

.PHONY: truth test-truth test-truth-spec test-truth-timed-spec test-truth-units test-truth-maps bench-truth
truth: $(TRUTH_RUN) $(TRUTH_PROBES) $(TRUTH_METERS) build/chains-joined-run build/chains-joined-meter build/truth-joined-probe
test-truth: truth build/framework-stock
	$(PYTHON) tools/truth_bench.py
test-truth-spec: $(TRUTH_SPEC) build/chains-joined-spec
	$(PYTHON) tools/truth_spec.py
test-truth-timed-spec: $(TRUTH_TIMED) build/chains-joined-timed
	$(PYTHON) tools/truth_spec.py --timed
test-truth-units: $(TRUTH_TESTS)
	set -e; for test in $^; do $$test -q; done
test-truth-maps: $(TRUTH_MAPS) build/chains-joined-maps $(TRUTH_RUN) build/chains-joined-run
	$(PYTHON) tools/truth_maps.py
bench-truth: $(TRUTH_RUN) build/chains-joined-run build/audit-stock
	$(PYTHON) tools/truth_bench.py --bench $(BENCH_ARGS)

build/truth-joined-phase-src/framework.rs: build/audit-chains-meter-src/framework.rs tools/truth_probe.py tools/reads_phases.py reads/probe.rs values/census.rs truth/eval.rs
	$(PYTHON) tools/truth_probe.py chains
build/truth-joined-probe: build/truth-joined-phase-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort --cfg truth_counts $(TRUTH_CFG) $< -o $@

.PHONY: test-truth-matrix
test-truth-matrix: $(TRUTH_MAPS) build/chains-joined-maps $(TRUTH_RUN) build/chains-joined-run build/framework-stock
	$(PYTHON) tools/truth_matrix.py

build/truth-plans-src/framework.rs: build/truth-src/framework.rs tools/truth_plans.py reads/probe.rs
	$(PYTHON) tools/truth_plans.py --instrument
build/truth-plans: build/truth-plans-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(TRUTH_CFG) $(TRUTH_FLAGS_group) $< -o $@
.PHONY: test-truth-plans
test-truth-plans: build/truth-plans build/framework-stock
	$(PYTHON) tools/truth_plans.py
