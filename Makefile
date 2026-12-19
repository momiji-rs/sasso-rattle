export PATH := $(HOME)/.cargo/bin:$(PATH)
export BAZEL ?= $(abspath ../../rattle/rattle/build/bazel)
export RUSTC ?= rustc
PYTHON ?= python3
RUSTFLAGS := --edition=2021 -O -Cpanic=abort -Clto=thin -Ccodegen-units=1
INPUTS := $(foreach group,large gate,$(addprefix build/$(group).,s u v r n e))
GENERATED := replay/src/kernels.rs layout/src/main.rs numbers/src/kernels.rs

.PHONY: test bench build proof mutation prepare layout clean numbers bench-numbers

test: build numbers
	$(PYTHON) tools/run.py
	$(PYTHON) tools/dimensions.py

bench: build
	$(PYTHON) tools/run.py --bench $(BENCH_ARGS)

proof:
	$(BAZEL) build //selector //rounding

mutation: proof
	$(PYTHON) tools/mutation.py

prepare: $(INPUTS) build/sasso.commit $(GENERATED)

$(INPUTS) build/sasso.commit $(GENERATED) &: tools/prepare.py tools/capture.rs
	$(PYTHON) tools/prepare.py

build: prepare build/rust
	$(BAZEL) build //replay

build/rust: replay/src/main.rs replay/src/kernels.rs rust-toolchain.toml Makefile
	$(RUSTC) $(RUSTFLAGS) $< -o $@

layout: prepare
	$(BAZEL) build //layout
	$(RUSTC) --edition=2021 -O layout/src/main.rs -o build/layout
	./build/layout > build/rust.sizes
	./bazel-bin/layout/layout > build/rattle.sizes
	@echo "Rust vs Rattle (bytes)"
	@paste build/rust.sizes build/rattle.sizes

clean:
	rm -rf build
	rm -f $(GENERATED)

numbers: prepare build/numbers
	$(BAZEL) build //numbers //numbers:numbers_proved

build/numbers: numbers/src/main.rs numbers/src/kernels.rs rust-toolchain.toml Makefile
	$(RUSTC) $(RUSTFLAGS) $< -o $@

bench-numbers: numbers
	$(PYTHON) tools/dimensions.py --bench $(BENCH_ARGS)
