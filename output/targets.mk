build/output-profile-src/framework.rs: build/function-src/framework.rs tools/output_profile.py output/profile.rs
	$(PYTHON) tools/output_profile.py

build/output-profile: build/output-profile-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O -Cpanic=abort -Ccodegen-units=1 $< -o $@

build/output-src/framework.rs: build/function-src/framework.rs tools/output_source.py output/path.rs output/selector.rs
	$(PYTHON) tools/output_source.py

build/output-run: build/output-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O -Cpanic=abort -Ccodegen-units=1 $< -o $@

.PHONY: output test-output test-output-units bench-output profile-output
output: build/output-run build/framework-stock
test-output: output
	$(PYTHON) tools/output_bench.py
test-output-units: build/output-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --test $< -o build/test-output
	build/test-output -q
bench-output: output
	$(PYTHON) tools/output_bench.py --bench $(BENCH_ARGS)
profile-output: build/output-profile build/function-run
	$(PYTHON) tools/output_times.py $(BENCH_ARGS)
