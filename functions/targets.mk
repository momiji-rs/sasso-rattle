.PHONY: functions test-functions test-functions-units bench-functions
FUNCTION_FLAGS := $(AOT_FLAGS) --extern functions=build/function-lib/libfunctions.rlib

build/function-src/framework.rs: build/aot-src/framework.rs tools/function_source.py functions/specialize.rs builtins/probes.rs
	$(PYTHON) tools/function_source.py

build/function-collect: build/function-src/framework.rs build/aot/libkernels.rlib
	$(EVAL_ENV) $(RUSTC) $(AOT_FLAGS) -Copt-level=1 --cfg profile_function $< -o $@

build/function-lib/libfunctions.rlib: build/function-collect tools/function_generate.py functions/scalar.scss functions/train.scss vm/series.scss vm/guards.scss builtins/palette.scss
	$(PYTHON) tools/function_generate.py

build/function-run: build/function-src/framework.rs build/function-lib/libfunctions.rlib functions/targets.mk
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O -Cpanic=abort -Ccodegen-units=1 $< -o $@

functions: build/framework-stock build/function-run

test-functions-units: build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --test build/function-src/framework.rs -o build/test-functions
	build/test-functions -q

test-functions: functions
	$(PYTHON) tools/function_bench.py

bench-functions: functions
	$(PYTHON) tools/function_bench.py --bench $(BENCH_ARGS)
