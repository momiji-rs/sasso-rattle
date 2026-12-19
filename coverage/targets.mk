COVERAGE_CFG := $(PROFILE46_CFG)
COVERAGE_VARIANTS := coverage coverage-names
COVERAGE_RUN := $(addprefix build/,$(addsuffix -run,$(COVERAGE_VARIANTS)))
COVERAGE_METERS := $(COVERAGE_RUN:-run=-meter)
COVERAGE_DETAILS := $(COVERAGE_RUN:-run=-extend-meter)
COVERAGE_SPEC := $(COVERAGE_RUN:-run=-spec)
COVERAGE_TIMED := $(COVERAGE_RUN:-run=-timed)
COVERAGE_TESTS := $(COVERAGE_RUN:-run=-test)
COVERAGE_MAPS := $(COVERAGE_RUN:-run=-maps)

build/coverage-src/framework.rs: build/prune-src/framework.rs tools/coverage_source.py coverage/compare.rs
	$(PYTHON) tools/coverage_source.py
build/coverage-names-src/framework.rs: build/coverage-src/framework.rs tools/coverage_names.py coverage/names.rs
	$(PYTHON) tools/coverage_names.py
$(COVERAGE_RUN): build/%-run: build/%-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(COVERAGE_CFG) $< -o $@
$(addprefix build/audit-,$(addsuffix -meter-src/framework.rs,$(COVERAGE_VARIANTS))): build/audit-%-meter-src/framework.rs: build/%-src/framework.rs tools/audit_source.py audit/traffic.rs
	$(PYTHON) tools/audit_source.py $* meter
$(COVERAGE_METERS): build/%-meter: build/audit-%-meter-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(COVERAGE_CFG) $< -o $@
$(COVERAGE_DETAILS): build/%-extend-meter: build/audit-%-meter-src/framework.rs tools/profile46_extend.py build/function-lib/libfunctions.rlib
	PYTHONPATH=tools $(PYTHON) -c 'from profile46_extend import instrument; instrument("meter", "$*", "$*")'
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(COVERAGE_CFG) $@-src/framework.rs -o $@

$(COVERAGE_RUN:-run=-src/spec.rs): build/%-src/spec.rs: build/%-src/framework.rs build/prune-src/spec.rs
	cmp $< build/prune-src/framework.rs
	cp build/prune-src/spec.rs $@
$(COVERAGE_SPEC): build/%-spec: build/%-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O $(COVERAGE_CFG) $< -o $@
$(COVERAGE_TIMED): build/%-timed: build/%-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(COVERAGE_CFG) $< -o $@
$(COVERAGE_RUN:-run=-maps-src/framework.rs): build/%-maps-src/framework.rs: build/%-src/framework.rs tools/segments_mapped_source.py segments/maps.rs
	$(PYTHON) tools/segments_mapped_source.py $*
$(COVERAGE_MAPS): build/%-maps: build/%-maps-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(COVERAGE_CFG) $< -o $@

build/coverage-names-test-src/checks.rs: coverage/name_checks.rs
$(COVERAGE_RUN:-run=-test-src/checks.rs): build/%-test-src/checks.rs: build/%-src/framework.rs build/leaf-test-src/checks.rs coverage/checks.rs lists/checks.rs segments/checks.rs prune/checks.rs
	mkdir -p $(@D)
	cp -R build/$*-src/. $(@D)
	cp build/leaf-test-src/checks.rs $@
	cat lists/checks.rs segments/checks.rs prune/checks.rs coverage/checks.rs $(if $(findstring names,$*),coverage/name_checks.rs) >> $(@D)/selector/mod.rs
$(COVERAGE_TESTS): build/%-test: build/%-test-src/checks.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(COVERAGE_CFG) --test $< -o $@

.PHONY: coverage test-coverage test-coverage-spec test-coverage-timed-spec test-coverage-units test-coverage-maps bench-coverage
coverage: $(COVERAGE_RUN) build/prune-stream-run $(COVERAGE_METERS) build/prune-stream-meter $(COVERAGE_DETAILS)
test-coverage: coverage build/framework-stock
	$(PYTHON) tools/coverage_bench.py
test-coverage-spec: $(COVERAGE_SPEC) build/prune-stream-spec
	$(PYTHON) tools/coverage_spec.py
test-coverage-timed-spec: $(COVERAGE_TIMED) build/prune-stream-timed
	$(PYTHON) tools/coverage_spec.py --timed
test-coverage-maps: $(COVERAGE_MAPS) build/prune-stream-maps $(COVERAGE_RUN) build/prune-stream-run
	$(PYTHON) tools/coverage_maps.py
test-coverage-units: $(COVERAGE_TESTS)
	set -e; for test in $^; do $$test -q; done
bench-coverage: $(COVERAGE_RUN) build/prune-stream-run build/audit-stock
	$(PYTHON) tools/coverage_bench.py --bench $(BENCH_ARGS)
