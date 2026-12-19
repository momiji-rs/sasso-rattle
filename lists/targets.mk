build/lists-src/framework.rs: build/dimensions-src/framework.rs tools/lists_source.py lists/guard.rs
	$(PYTHON) tools/lists_source.py

build/lists-src/spec.rs: build/lists-src/framework.rs extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > $@
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::fusion::configure(\&mode);/' extend/spec.rs >> $@

build/lists-%-run: build/lists-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg $* $< -o $@
build/lists-%-spec: build/lists-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O --cfg $* $< -o $@
build/lists-%-timed: build/lists-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg $* $< -o $@

LISTS_MODES := before_cache after_cache
.PHONY: test-lists-spec test-lists-timed-spec
test-lists-spec: build/dimensions-single-spec $(foreach v,$(LISTS_MODES),build/lists-$(v)-spec)
	$(PYTHON) tools/lists_spec.py
test-lists-timed-spec: build/dimensions-single-timed $(foreach v,$(LISTS_MODES),build/lists-$(v)-timed)
	$(PYTHON) tools/lists_spec.py --timed

build/audit-lists-meter-src/framework.rs: build/lists-src/framework.rs tools/lists_observer.py lists/observer.rs tools/audit_source.py audit/traffic.rs
	$(PYTHON) tools/lists_observer.py

build/lists-%-observer: build/audit-lists-meter-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort --cfg list_counts --cfg $* $< -o $@

.PHONY: test-lists-units
test-lists-units: build/lists-src/framework.rs build/function-lib/libfunctions.rlib partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs lists/checks.rs
	mkdir -p build/lists-test-src
	cp -R build/lists-src/. build/lists-test-src
	cat $< > build/lists-test-src/checks.rs
	echo 'use eval::fusion as candidate; const CANDIDATES: &[&str] = &["leaf","type","predicate","channel","pair","product","tests","all"];' >> build/lists-test-src/checks.rs
	cat partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs >> build/lists-test-src/checks.rs
	cat lists/checks.rs >> build/lists-test-src/selector/mod.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --cfg before_cache --test build/lists-test-src/checks.rs -o build/test-lists
	build/test-lists -q

LISTS_RUN := build/dimensions-single-run $(foreach v,$(LISTS_MODES),build/lists-$(v)-run)
.PHONY: test-lists bench-lists
test-lists: $(LISTS_RUN) build/framework-stock build/dimensions-single-spec $(foreach v,$(LISTS_MODES),build/lists-$(v)-spec) $(foreach v,baseline $(LISTS_MODES),build/lists-$(v)-observer)
	$(PYTHON) tools/lists_bench.py
bench-lists: $(LISTS_RUN)
	$(PYTHON) tools/lists_bench.py --bench $(BENCH_ARGS)
