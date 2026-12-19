.PHONY: runtime test-runtime bench-runtime test-runtime-units bench-frameworks
RUNTIME_PATCH := tools/runtime_source.py runtime/map-index.patch runtime/reduction.rs

build/index-src/main.rs build/fold-src/main.rs &: $(EVAL_SRC) $(RUNTIME_PATCH)
	$(PYTHON) tools/runtime_source.py
	touch build/index-src/main.rs build/fold-src/main.rs

build/index-rust build/fold-rust: build/%-rust: build/%-src/main.rs rust-toolchain.toml runtime/targets.mk
	$(EVAL_ENV) $(RUSTC) $(RUSTFLAGS) --cfg 'feature="arena"' $< -o $@

build/libcomponent.rlib: $(EVAL_SRC) rust-toolchain.toml runtime/targets.mk
	$(EVAL_ENV) $(RUSTC) --edition=2021 -O -Ccodegen-units=1 -Cpanic=abort --crate-type=rlib --crate-name=sasso_core build/eval-upstream/src/lib.rs -o $@

build/components: runtime/components.rs build/libcomponent.rlib runtime/targets.mk
	$(RUSTC) $(RUSTFLAGS) --extern sasso_core=build/libcomponent.rlib $< -o $@

runtime: build/eval-arena build/index-rust build/fold-rust build/components build/eval-inputs/generated/large.scss

test-runtime: runtime
	$(PYTHON) tools/runtime.py

test-runtime-units: build/index-src/main.rs build/fold-src/main.rs
	@set -e; for engine in index fold; do \
		$(EVAL_ENV) $(RUSTC) --edition=2021 --test build/$$engine-src/lib.rs -o build/test-$$engine; \
		build/test-$$engine -q; \
	done

bench-runtime: runtime
	$(PYTHON) tools/runtime.py --bench $(BENCH_ARGS)

build/framework-stock: DIR = build/eval-upstream/src
build/framework-index: DIR = build/index-src
build/framework-fold: DIR = build/fold-src
build/framework-stock: $(EVAL_SRC)
build/framework-index: build/index-src/main.rs
build/framework-fold: build/fold-src/main.rs
build/framework-stock build/framework-index build/framework-fold: runtime/framework.rs runtime/targets.mk rust-toolchain.toml
	cat $(DIR)/lib.rs runtime/framework.rs > $(DIR)/framework.rs
	$(EVAL_ENV) $(RUSTC) $(RUSTFLAGS) $(DIR)/framework.rs -o $@

bench-frameworks: build/framework-stock build/framework-index build/framework-fold
	$(PYTHON) tools/frameworks.py --bench $(BENCH_ARGS)
