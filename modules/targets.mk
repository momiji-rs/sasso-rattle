.PHONY: modules test-modules test-modules-units bench-modules
MODULE_PATCH := tools/module_source.py modules/exports.rs modules/snapshot.rs

build/modules-src/bench.rs: build/rules-src/bench.rs $(MODULE_PATCH)
	$(PYTHON) tools/module_source.py
	touch $@

build/modules-fast: build/modules-src/bench.rs modules/targets.mk rust-toolchain.toml
	$(EVAL_ENV) $(RUSTC) $(RUSTFLAGS) --cfg export_snapshot $< -o $@

modules: rules build/modules-fast

test-modules: modules
	$(PYTHON) tools/module_bench.py

test-modules-units: build/modules-src/bench.rs
	$(EVAL_ENV) $(RUSTC) --edition=2021 --cfg export_snapshot --test $< -o build/test-modules
	build/test-modules -q

bench-modules: modules
	$(PYTHON) tools/module_bench.py --bench $(BENCH_ARGS)
