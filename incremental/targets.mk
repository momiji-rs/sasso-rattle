.PHONY: edits test-edits test-edits-units bench-edits
EDIT_ENGINES := stock hybrid scalar
EDIT_BINS := $(addprefix build/edit-,$(EDIT_ENGINES))
EDIT_SRCS := $(foreach e,$(EDIT_ENGINES),build/edit-$(e)-src/bench.rs) build/edit-scalar-src/probed.rs
EDIT_PATCH := tools/edit_source.py incremental/scalars.rs incremental/edit.rs incremental/driver.rs

$(EDIT_SRCS) &: $(EVAL_SRC) $(EDIT_PATCH) $(CALL_INPUTS)
	$(PYTHON) tools/edit_source.py
	touch $(EDIT_SRCS)

$(EDIT_BINS): build/edit-%: build/edit-%-src/bench.rs incremental/targets.mk rust-toolchain.toml
	$(EVAL_ENV) $(RUSTC) $(RUSTFLAGS) $< -o $@

build/edit-counts: build/edit-scalar-src/probed.rs incremental/targets.mk rust-toolchain.toml
	$(EVAL_ENV) $(RUSTC) --edition=2021 -Copt-level=1 -Cpanic=abort --cfg call_counts $< -o $@

edits: build/framework-stock $(EDIT_BINS) build/edit-counts build/eval-inputs/generated/large.scss

test-edits: edits
	$(PYTHON) tools/edit_bench.py
	$(PYTHON) tools/edit_files.py

test-edits-units: $(EDIT_SRCS)
	$(EVAL_ENV) $(RUSTC) --edition=2021 --test build/edit-scalar-src/bench.rs -o build/test-edit-scalar
	build/test-edit-scalar -q

bench-edits: edits
	$(PYTHON) tools/edit_bench.py --bench $(BENCH_ARGS)
