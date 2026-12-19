SEGMENTS := atoms parts both thin
SEGMENT_FLAGS_atoms := --cfg share_atoms
SEGMENT_FLAGS_parts := --cfg share_parts
SEGMENT_FLAGS_both := --cfg share_atoms --cfg share_parts
SEGMENT_FLAGS_thin := $(SEGMENT_FLAGS_both) --cfg thin
SEGMENT_RUN := $(foreach v,$(SEGMENTS),build/segments-$(v)-run)
SEGMENT_COUNTS := $(foreach v,owned $(SEGMENTS),build/segments-$(v)-counts)
SEGMENT_METER := $(foreach v,$(SEGMENTS),build/segments-$(v)-meter)

build/segments-src/framework.rs: build/tailguard-src/framework.rs tools/segments_source.py segments/segment.rs
	$(PYTHON) tools/segments_source.py

build/audit-segments-meter-src/framework.rs: build/segments-src/framework.rs tools/audit_source.py audit/traffic.rs
	$(PYTHON) tools/segments_source.py --meter

$(SEGMENT_RUN): build/segments-%-run: build/segments-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache $(SEGMENT_FLAGS_$*) $< -o $@

$(SEGMENT_COUNTS): build/segments-%-counts: build/segments-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort --cfg after_cache --cfg segment_counts $(SEGMENT_FLAGS_$*) $< -o $@

$(SEGMENT_METER): build/segments-%-meter: build/audit-segments-meter-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache $(SEGMENT_FLAGS_$*) $< -o $@

.PHONY: segments
segments: $(SEGMENT_RUN) $(SEGMENT_COUNTS) $(SEGMENT_METER) build/audit-tailguard-meter build/tailguard-run

SEGMENT_SPEC := $(foreach v,$(SEGMENTS),build/segments-$(v)-spec)
SEGMENT_TIMED := $(foreach v,$(SEGMENTS),build/segments-$(v)-timed)
build/segments-src/spec.rs: build/segments-src/framework.rs extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > $@
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::fusion::configure("all"); eval::plans::configure("all"); eval::pathmemo::configure("bounded"); eval::tailguard::configure(\&mode);/' extend/spec.rs >> $@
$(SEGMENT_SPEC): build/segments-%-spec: build/segments-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O --cfg after_cache $(SEGMENT_FLAGS_$*) $< -o $@
$(SEGMENT_TIMED): build/segments-%-timed: build/segments-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache $(SEGMENT_FLAGS_$*) $< -o $@

.PHONY: test-segments-spec test-segments-timed-spec
test-segments-spec: build/tailguard-spec $(SEGMENT_SPEC)
	$(PYTHON) tools/segments_spec.py
test-segments-timed-spec: build/tailguard-timed $(SEGMENT_TIMED)
	$(PYTHON) tools/segments_spec.py --timed

build/segments-test-src/checks.rs: build/segments-src/framework.rs segments/checks.rs build/function-lib/libfunctions.rlib partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs plans/checks.rs pathmemo/checks.rs shades/checks.rs contrast/checks.rs scan/checks.rs tailguard/checks.rs lists/checks.rs
	mkdir -p build/segments-test-src
	cp -R build/segments-src/. build/segments-test-src
	cat $< > build/segments-test-src/checks.rs
	echo 'use eval::fusion as candidate; const CANDIDATES: &[&str] = &["leaf","type","predicate","channel","pair","product","tests","all"];' >> build/segments-test-src/checks.rs
	cat partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs plans/checks.rs pathmemo/checks.rs shades/checks.rs contrast/checks.rs scan/checks.rs tailguard/checks.rs >> build/segments-test-src/checks.rs
	cat lists/checks.rs segments/checks.rs >> build/segments-test-src/selector/mod.rs

SEGMENT_TESTS := $(foreach v,$(SEGMENTS),build/segments-$(v)-test)
$(SEGMENT_TESTS): build/segments-%-test: build/segments-test-src/checks.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --cfg after_cache $(SEGMENT_FLAGS_$*) --test $< -o $@

.PHONY: test-segments-units
test-segments-units: $(SEGMENT_TESTS)
	set -e; for test in $^; do $$test -q; done

.PHONY: test-segments bench-segments bench-segments-memory
test-segments: segments build/framework-stock
	$(PYTHON) tools/segments_bench.py
bench-segments: $(SEGMENT_RUN) build/tailguard-run
	$(PYTHON) tools/segments_bench.py --bench $(BENCH_ARGS)
bench-segments-memory: $(SEGMENT_RUN) build/tailguard-run
	SEGMENTS_MEMORY=1 $(PYTHON) tools/segments_bench.py --bench $(BENCH_ARGS)

SEGMENT_MAPS := $(foreach v,$(SEGMENTS),build/segments-$(v)-maps)
build/segments-owned-maps-src/framework.rs: build/tailguard-src/framework.rs
build/segments-candidate-maps-src/framework.rs: build/segments-src/framework.rs
build/segments-owned-maps-src/framework.rs build/segments-candidate-maps-src/framework.rs: build/segments-%-maps-src/framework.rs: tools/segments_mapped_source.py segments/maps.rs
	$(PYTHON) tools/segments_mapped_source.py $*
build/segments-owned-maps: build/segments-owned-maps-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --cfg after_cache $< -o $@
$(SEGMENT_MAPS): build/segments-%-maps: build/segments-candidate-maps-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --cfg after_cache $(SEGMENT_FLAGS_$*) $< -o $@
.PHONY: test-segments-maps
test-segments-maps: build/segments-owned-maps $(SEGMENT_MAPS) $(SEGMENT_RUN) build/tailguard-run
	$(PYTHON) tools/segments_maps.py

.PHONY: bench-segments-pairs
bench-segments-pairs: build/segments-thin-run build/tailguard-run
	$(PYTHON) tools/segments_pairs.py --bench $(BENCH_ARGS)

.PHONY: bench-segments-stock
bench-segments-stock: build/segments-thin-run build/tailguard-run build/audit-stock
	SEGMENTS_STOCK=1 $(PYTHON) tools/segments_pairs.py --bench $(BENCH_ARGS)
