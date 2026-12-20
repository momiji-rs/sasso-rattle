build/branch-inspect-src/framework.rs: build/truth-plans-src/framework.rs tools/branch_inspect.py branch/inspect.rs
	$(PYTHON) tools/branch_inspect.py --instrument
build/branch-inspect: build/branch-inspect-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(TRUTH_CFG) $(TRUTH_FLAGS_group) $< -o $@
.PHONY: test-branch-inspect
test-branch-inspect: build/branch-inspect build/framework-stock
	$(PYTHON) tools/branch_inspect.py

BRANCH_CFG := $(CHAINS_CFG) --cfg group_truth
BRANCH_MODES := literal direct jump both
BRANCH_RUN := $(foreach m,$(BRANCH_MODES),build/branch-$(m)-run)
BRANCH_TESTS := $(BRANCH_RUN:-run=-test)
BRANCH_SPEC := $(BRANCH_RUN:-run=-spec)
BRANCH_TIMED := $(BRANCH_RUN:-run=-timed)
BRANCH_MAPS := $(BRANCH_RUN:-run=-maps)
BRANCH_PROBES := $(BRANCH_RUN:-run=-probe)
BRANCH_SRC := $(BRANCH_RUN:-run=-src/framework.rs)

$(BRANCH_SRC): build/branch-%-src/framework.rs: build/truth-src/framework.rs build/chains-src/framework.rs tools/branch_source.py branch/compare.rs branch/jump.rs
	$(PYTHON) tools/branch_source.py $*
$(BRANCH_RUN): build/branch-%-run: build/branch-%-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(BRANCH_CFG) $< -o $@
$(BRANCH_SRC:/framework.rs=/spec.rs): build/branch-%-src/spec.rs: build/branch-%-src/framework.rs build/reads-src/spec.rs
	cmp $< build/reads-src/framework.rs
	cp build/reads-src/spec.rs $@
$(BRANCH_SPEC): build/branch-%-spec: build/branch-%-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O $(BRANCH_CFG) $< -o $@
$(BRANCH_TIMED): build/branch-%-timed: build/branch-%-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(BRANCH_CFG) $< -o $@

BRANCH_TEST_SRC := $(BRANCH_RUN:-run=-test-src/checks.rs)
$(BRANCH_TEST_SRC): build/branch-%-test-src/checks.rs: build/branch-%-src/framework.rs build/reads-test-src/checks.rs
	mkdir -p $(@D)
	cp -R build/branch-$*-src/. $(@D)
	cp build/reads-test-src/checks.rs $@
	cp build/reads-test-src/selector/mod.rs $(@D)/selector/mod.rs
	cat reads/checks.rs >> $(@D)/value.rs
$(BRANCH_TESTS): build/branch-%-test: build/branch-%-test-src/checks.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(BRANCH_CFG) --test $< -o $@
$(BRANCH_RUN:-run=-maps-src/framework.rs): build/branch-%-maps-src/framework.rs: build/branch-%-src/framework.rs tools/segments_mapped_source.py segments/maps.rs
	$(PYTHON) tools/segments_mapped_source.py branch-$*
$(BRANCH_MAPS): build/branch-%-maps: build/branch-%-maps-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(BRANCH_CFG) $< -o $@

build/branch-joined-probe-src/framework.rs: build/chains-src/framework.rs
build/branch-group-probe-src/framework.rs: build/truth-src/framework.rs
$(BRANCH_RUN:-run=-probe-src/framework.rs): build/branch-%-probe-src/framework.rs: build/branch-%-src/framework.rs
BRANCH_PROBES += build/branch-joined-probe build/branch-group-probe
$(BRANCH_PROBES:-probe=-probe-src/framework.rs): build/branch-%-probe-src/framework.rs: tools/branch_probe.py values/census.rs
	$(PYTHON) tools/branch_probe.py $*
$(BRANCH_PROBES): build/branch-%-probe: build/branch-%-probe-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort --cfg branch_counts $(BRANCH_CFG) $< -o $@

.PHONY: branch test-branch test-branch-spec test-branch-timed-spec test-branch-units test-branch-maps bench-branch test-branch-matrix
BRANCH_DRIVERS := $(BRANCH_RUN) build/chains-joined-run build/truth-group-run
BRANCH_MAPPED := $(BRANCH_MAPS) build/chains-joined-maps build/truth-group-maps
branch: $(BRANCH_DRIVERS) $(BRANCH_PROBES)
test-branch: branch build/framework-stock
	$(PYTHON) tools/branch_bench.py
test-branch-spec: $(BRANCH_SPEC) build/chains-joined-spec
	$(PYTHON) tools/branch_spec.py
test-branch-timed-spec: $(BRANCH_TIMED) build/chains-joined-timed
	$(PYTHON) tools/branch_spec.py --timed
test-branch-units: $(BRANCH_TESTS)
	set -e; for test in $^; do $$test -q; done
test-branch-maps: $(BRANCH_MAPPED) $(BRANCH_DRIVERS)
	$(PYTHON) tools/branch_maps.py
test-branch-matrix: $(BRANCH_MAPPED) $(BRANCH_DRIVERS) build/framework-stock
	$(PYTHON) tools/branch_matrix.py
bench-branch: $(BRANCH_DRIVERS) build/audit-stock
	$(PYTHON) tools/branch_bench.py --bench $(BENCH_ARGS)

build/branch-fallback-src/framework.rs: build/branch-both-src/framework.rs tools/branch_fallback.py branch/fallback.rs
	$(PYTHON) tools/branch_fallback.py --instrument
build/branch-fallback: build/branch-fallback-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(BRANCH_CFG) $< -o $@
.PHONY: test-branch-fallback
test-branch-fallback: build/branch-fallback build/framework-stock
	$(PYTHON) tools/branch_fallback.py
