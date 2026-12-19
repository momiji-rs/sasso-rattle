.PHONY: aot test-aot test-aot-units bench-aot
AOT_FLAGS := --edition=2021 --extern kernels=build/aot/libkernels.rlib

build/aot-src/framework.rs: build/value-numeric-src/framework.rs tools/aot_source.py aot/dispatch.rs
	$(PYTHON) tools/aot_source.py

build/aot-collect: build/aot-src/framework.rs rust-toolchain.toml
	$(EVAL_ENV) $(RUSTC) --edition=2021 -Copt-level=1 --cfg trace_only $< -o $@

build/aot/libkernels.rlib: build/aot-collect tools/aot_generate.py vm/series.scss vm/guards.scss
	$(PYTHON) tools/aot_generate.py

build/aot-run: build/aot-src/framework.rs build/aot/libkernels.rlib aot/targets.mk
	$(EVAL_ENV) $(RUSTC) $(AOT_FLAGS) -O -Cpanic=abort -Ccodegen-units=1 $< -o $@

aot: build/framework-stock build/aot-run

test-aot: aot
	$(PYTHON) tools/aot_bench.py

test-aot-units: build/aot/libkernels.rlib
	$(EVAL_ENV) $(RUSTC) $(AOT_FLAGS) --test build/aot-src/lib.rs -o build/test-aot
	build/test-aot -q

bench-aot: aot
	$(PYTHON) tools/aot_bench.py --bench $(BENCH_ARGS)
