build/extend-profile-src/framework.rs: build/output-src/framework.rs tools/extend_profile.py extend/timers.rs
	$(PYTHON) tools/extend_profile.py

build/extend-profile: build/extend-profile-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O -Cpanic=abort -Ccodegen-units=1 $< -o $@

build/extend-src/framework.rs: build/output-src/framework.rs tools/extend_source.py extend/index.rs
	$(PYTHON) tools/extend_source.py

build/extend-run: build/extend-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O -Cpanic=abort -Ccodegen-units=1 $< -o $@

.PHONY: extend test-extend test-extend-units bench-extend profile-extend
extend: build/extend-run build/output-run build/framework-stock

test-extend-units: build/extend-direct-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --test $< -o build/test-extend
	build/test-extend -q

test-extend: extend build/extend-direct
	$(PYTHON) tools/extend_bench.py
	$(PYTHON) tools/extend_boundary.py
	$(PYTHON) tools/extend_late.py

bench-extend: extend
	$(PYTHON) tools/extend_bench.py --bench $(BENCH_ARGS)

profile-extend: build/extend-profile build/output-run
	$(PYTHON) tools/extend_times.py $(BENCH_ARGS)

build/extend-spec: build/extend-direct-src/framework.rs build/function-lib/libfunctions.rlib extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > build/extend-direct-src/spec.rs
	cat extend/spec.rs >> build/extend-direct-src/spec.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O build/extend-direct-src/spec.rs -o $@

.PHONY: test-extend-spec process-extend
test-extend-spec: build/extend-spec
	$(PYTHON) tools/extend_spec.py

process-extend: extend
	$(PYTHON) tools/extend_process.py $(BENCH_ARGS)

build/extend-direct-src/framework.rs: build/extend-src/framework.rs tools/extend_direct.py extend/direct.rs
	$(PYTHON) tools/extend_direct.py

build/extend-direct: build/extend-direct-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O -Cpanic=abort -Ccodegen-units=1 $< -o $@

.PHONY: bench-extend-direct
bench-extend-direct: build/extend-direct build/framework-stock
	$(PYTHON) tools/extend_late.py --bench $(BENCH_ARGS)

.PHONY: process-extend-direct
process-extend-direct: build/extend-direct build/framework-stock build/output-run
	EXTEND_PROCESS=1 $(PYTHON) tools/extend_late.py $(BENCH_ARGS)
