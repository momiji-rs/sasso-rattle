build/fusion-profile-src/framework.rs: build/early-src/framework.rs tools/fusion_profile.py fusion/profile.rs
	$(PYTHON) tools/fusion_profile.py

build/fusion-profile: build/fusion-profile-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $< -o $@

build/fusion-src/framework.rs: build/early-src/framework.rs tools/fusion_source.py fusion/operators.rs fusion/operands.rs
	$(PYTHON) tools/fusion_source.py

build/fusion-run: build/fusion-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O -Cpanic=abort -Ccodegen-units=1 $< -o $@

build/fusion-spec: build/fusion-src/framework.rs build/function-lib/libfunctions.rlib extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > build/fusion-src/spec.rs
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::fusion::configure(\&mode);/' extend/spec.rs >> build/fusion-src/spec.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O build/fusion-src/spec.rs -o $@

.PHONY: test-fusion-units
test-fusion-units: build/fusion-src/framework.rs build/function-lib/libfunctions.rlib partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs fusion/guards.scss fusion/warnings.scss
	cat $< > build/fusion-src/checks.rs
	echo 'use eval::fusion as candidate; const CANDIDATES: &[&str] = &["leaf","type","predicate","channel","pair","product","tests","all"];' >> build/fusion-src/checks.rs
	cat partial/checks.rs intrinsic/checks.rs bindings/checks.rs early/checks.rs fusion/checks.rs >> build/fusion-src/checks.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --test build/fusion-src/checks.rs -o build/test-fusion
	build/test-fusion -q

.PHONY: test-fusion-spec test-fusion bench-fusion
test-fusion-spec: build/fusion-spec build/early-spec
	$(PYTHON) tools/fusion_spec.py
test-fusion: build/fusion-profile build/fusion-run build/early-run build/framework-stock build/fusion-spec build/early-spec
	$(PYTHON) tools/fusion_bench.py
bench-fusion: build/fusion-run build/early-run
	$(PYTHON) tools/fusion_bench.py --bench $(BENCH_ARGS)

# Repeat with the same panic and code generation flags as the timed drivers.
build/early-timed-spec build/fusion-timed-spec: build/%-timed-spec: build/%-spec
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O -Cpanic=abort -Ccodegen-units=1 build/$*-src/spec.rs -o $@

.PHONY: test-fusion-timed-spec
test-fusion-timed-spec: build/early-timed-spec build/fusion-timed-spec
	$(PYTHON) tools/fusion_spec.py --timed

build/fusion-visits: build/fusion-src/framework.rs tools/fusion_visits.py build/function-lib/libfunctions.rlib
	$(PYTHON) tools/fusion_visits.py --instrument
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort build/fusion-visits-src/framework.rs -o $@

.PHONY: test-fusion-visits
test-fusion-visits: test-fusion build/fusion-visits
	$(PYTHON) tools/fusion_visits.py
