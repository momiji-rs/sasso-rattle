build/dispatch-src/framework.rs: build/fusion-src/framework.rs tools/dispatch_source.py dispatch/execute.rs dispatch/plan.rs
	$(PYTHON) tools/dispatch_source.py

build/dispatch-src/spec.rs: build/dispatch-src/framework.rs extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > $@
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::fusion::configure(\&mode);/' extend/spec.rs >> $@

DISPATCH_FLAGS = $(FUNCTION_FLAGS) -O -Cpanic=abort -Ccodegen-units=1
build/dispatch-%-run: build/dispatch-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg $* $< -o $@

build/dispatch-%-spec: build/dispatch-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O --cfg $* $< -o $@

build/dispatch-%-timed: build/dispatch-src/spec.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) --cfg $* $< -o $@

.PHONY: test-dispatch-spec test-dispatch-timed-spec test-dispatch-units
test-dispatch-spec: build/fusion-spec build/dispatch-direct-spec build/dispatch-filter-spec
	$(PYTHON) tools/dispatch_spec.py
test-dispatch-timed-spec: build/fusion-timed-spec build/dispatch-direct-timed build/dispatch-filter-timed
	$(PYTHON) tools/dispatch_spec.py --timed
test-dispatch-units: build/dispatch-src/framework.rs build/function-lib/libfunctions.rlib partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs
	cat $< > build/dispatch-src/checks.rs
	echo 'use eval::fusion as candidate; const CANDIDATES: &[&str] = &["leaf","type","predicate","channel","pair","product","tests","all"];' >> build/dispatch-src/checks.rs
	cat partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs dispatch/checks.rs >> build/dispatch-src/checks.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --test build/dispatch-src/checks.rs -o build/test-dispatch
	build/test-dispatch -q

build/dispatch-%-replay: build/%-src/framework.rs tools/dispatch_replay.py dispatch/replay.rs build/function-lib/libfunctions.rlib
	$(PYTHON) tools/dispatch_replay.py $*
	$(EVAL_ENV) $(RUSTC) $(DISPATCH_FLAGS) build/dispatch-$*-replay-src/framework.rs -o $@

build/dispatch-%-audit: build/%-src/framework.rs tools/dispatch_audit.py build/function-lib/libfunctions.rlib
	$(PYTHON) tools/dispatch_audit.py $*
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort --cfg numeric_counts build/dispatch-$*-audit-src/framework.rs -o $@

DISPATCH_RUN := build/fusion-run build/dispatch-filter-run build/dispatch-direct-run
DISPATCH_PARSE := build/dispatch-fusion-replay build/dispatch-dispatch-replay
.PHONY: test-dispatch bench-dispatch
test-dispatch: $(DISPATCH_RUN) $(DISPATCH_PARSE) build/framework-stock build/fusion-spec build/dispatch-filter-spec build/dispatch-direct-spec build/storage-fusion-meter build/storage-dispatch-meter build/dispatch-fusion-audit build/dispatch-dispatch-audit
	$(PYTHON) tools/dispatch_bench.py

bench-dispatch: $(DISPATCH_RUN) $(DISPATCH_PARSE)
	$(PYTHON) tools/dispatch_bench.py --bench $(BENCH_ARGS)
