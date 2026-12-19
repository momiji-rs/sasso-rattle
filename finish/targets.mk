FINISH := reuse direct
FINISH_FLAGS := --cfg after_cache $(SEGMENT_FLAGS_thin)
FINISH_RUN := $(foreach v,$(FINISH),build/finish-$(v)-run)
FINISH_METER := $(foreach v,$(FINISH),build/finish-$(v)-meter)
FINISH_SPEC := $(foreach v,$(FINISH),build/finish-$(v)-spec)
FINISH_TIMED := $(foreach v,$(FINISH),build/finish-$(v)-timed)

build/finish-%-src/framework.rs: build/segments-src/framework.rs tools/finish_source.py finish/filter.rs finish/parts.rs
	$(PYTHON) tools/finish_source.py $*

$(FINISH_RUN): build/finish-%-run: build/finish-%-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(FINISH_FLAGS) $< -o $@

build/finish-counts: build/finish-direct-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(FINISH_FLAGS) --cfg finish_counts $< -o $@

build/audit-finish-%-meter-src/framework.rs: build/finish-%-src/framework.rs tools/audit_source.py audit/traffic.rs
	$(PYTHON) tools/audit_source.py finish-$* meter
$(FINISH_METER): build/finish-%-meter: build/audit-finish-%-meter-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(FINISH_FLAGS) $< -o $@

build/finish-%-src/spec.rs: build/finish-%-src/framework.rs extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > $@
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::fusion::configure("all"); eval::plans::configure("all"); eval::pathmemo::configure("bounded"); eval::tailguard::configure(\&mode);/' extend/spec.rs >> $@
$(FINISH_SPEC): build/finish-%-spec: build/finish-%-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O $(FINISH_FLAGS) $< -o $@
$(FINISH_TIMED): build/finish-%-timed: build/finish-%-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) $(FINISH_FLAGS) $< -o $@

.PRECIOUS: build/finish-%-src/framework.rs build/finish-%-src/spec.rs build/audit-finish-%-meter-src/framework.rs
.PHONY: test-finish-spec test-finish-timed-spec test-finish bench-finish
test-finish-spec: build/segments-thin-spec $(FINISH_SPEC)
	$(PYTHON) tools/finish_spec.py
test-finish-timed-spec: build/segments-thin-timed $(FINISH_TIMED)
	$(PYTHON) tools/finish_spec.py --timed
test-finish: $(FINISH_RUN) $(FINISH_METER) build/finish-counts build/segments-thin-run build/segments-thin-meter build/framework-stock
	$(PYTHON) tools/finish_bench.py
bench-finish: $(FINISH_RUN) build/segments-thin-run build/tailguard-run
	$(PYTHON) tools/finish_bench.py --bench $(BENCH_ARGS)

FINISH_MAPS := $(foreach v,$(FINISH),build/finish-$(v)-maps)
FINISH_TESTS := $(foreach v,$(FINISH),build/finish-$(v)-test)
build/finish-%-maps-src/framework.rs: build/finish-%-src/framework.rs tools/segments_mapped_source.py segments/maps.rs
	$(PYTHON) tools/segments_mapped_source.py finish-$*
$(FINISH_MAPS): build/finish-%-maps: build/finish-%-maps-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(FINISH_FLAGS) $< -o $@

build/finish-%-test-src/checks.rs: build/finish-%-src/framework.rs build/segments-test-src/checks.rs finish/checks.rs
	mkdir -p $(@D)
	cp -R build/finish-$*-src/. $(@D)
	# Both variants retain the experiment 39 framework and test driver.
	cmp $< build/segments-src/framework.rs
	cp build/segments-test-src/checks.rs $@
	cat lists/checks.rs segments/checks.rs finish/checks.rs >> $(@D)/selector/mod.rs
$(FINISH_TESTS): build/finish-%-test: build/finish-%-test-src/checks.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(FINISH_FLAGS) $(if $(filter direct,$*),--cfg direct_parts) --test $< -o $@

.PRECIOUS: build/finish-%-maps-src/framework.rs build/finish-%-test-src/checks.rs
.PHONY: test-finish-maps test-finish-units
test-finish-maps: $(FINISH_MAPS) $(FINISH_RUN) build/segments-thin-maps build/segments-thin-run
	$(PYTHON) tools/finish_maps.py
test-finish-units: $(FINISH_TESTS)
	set -e; for test in $^; do $$test -q; done
