build/pathmemo-src/framework.rs: build/plans-src/framework.rs tools/pathmemo_source.py pathmemo/cache.rs
	$(PYTHON) tools/pathmemo_source.py

build/pathmemo-profile: build/pathmemo-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort --cfg after_cache --cfg path_counts $< -o $@

build/pathmemo-run: build/pathmemo-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache $< -o $@

build/pathmemo-src/spec.rs: build/pathmemo-src/framework.rs extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > $@
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::fusion::configure("all"); eval::plans::configure("all"); eval::pathmemo::configure(\&mode);/' extend/spec.rs >> $@
build/pathmemo-spec: build/pathmemo-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O --cfg after_cache $< -o $@
build/pathmemo-timed: build/pathmemo-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg after_cache $< -o $@

.PHONY: test-pathmemo-spec test-pathmemo-timed-spec test-pathmemo bench-pathmemo
test-pathmemo-spec: build/plans-spec build/pathmemo-spec
	$(PYTHON) tools/pathmemo_spec.py
test-pathmemo-timed-spec: build/plans-timed build/pathmemo-timed
	$(PYTHON) tools/pathmemo_spec.py --timed

PATHMEMO_RUN := build/plans-run build/pathmemo-run
test-pathmemo: $(PATHMEMO_RUN) build/framework-stock build/pathmemo-profile build/plans-spec build/pathmemo-spec
	$(PYTHON) tools/pathmemo_bench.py
bench-pathmemo: $(PATHMEMO_RUN)
	$(PYTHON) tools/pathmemo_bench.py --bench $(BENCH_ARGS)

.PHONY: test-pathmemo-units
test-pathmemo-units: build/pathmemo-src/framework.rs build/function-lib/libfunctions.rlib partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs plans/checks.rs pathmemo/checks.rs lists/checks.rs
	mkdir -p build/pathmemo-test-src
	cp -R build/pathmemo-src/. build/pathmemo-test-src
	cat $< > build/pathmemo-test-src/checks.rs
	echo 'use eval::fusion as candidate; const CANDIDATES: &[&str] = &["leaf","type","predicate","channel","pair","product","tests","all"];' >> build/pathmemo-test-src/checks.rs
	cat partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs dimensions/checks.rs plans/checks.rs pathmemo/checks.rs >> build/pathmemo-test-src/checks.rs
	cat lists/checks.rs >> build/pathmemo-test-src/selector/mod.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --cfg after_cache --test build/pathmemo-test-src/checks.rs -o build/test-pathmemo
	build/test-pathmemo -q

.PHONY: bench-pathmemo-stock
bench-pathmemo-stock: $(PATHMEMO_RUN) build/audit-stock
	$(PYTHON) tools/pathmemo_stock.py --bench $(BENCH_ARGS)
