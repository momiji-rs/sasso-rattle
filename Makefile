export PATH := $(HOME)/.cargo/bin:$(PATH)
export BAZEL ?= $(abspath ../../rattle/rattle/build/bazel)
export RUSTC ?= rustc
PYTHON ?= python3
RUSTFLAGS := --edition=2021 -O -Cpanic=abort -Clto=thin -Ccodegen-units=1
INPUTS := $(foreach group,large gate,$(addprefix build/$(group).,s u v r))

.PHONY: test bench build proof mutation prepare layout clean

test: build
	$(PYTHON) tools/run.py

bench: build
	$(PYTHON) tools/run.py --bench $(BENCH_ARGS)

proof:
	$(BAZEL) build //selector

mutation: proof
	$(PYTHON) tools/mutation.py

prepare: $(INPUTS) build/sasso.commit replay/src/kernels.rs layout/src/main.rs

$(INPUTS) build/sasso.commit replay/src/kernels.rs layout/src/main.rs &: tools/prepare.py tools/capture.rs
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
	rm -f replay/src/kernels.rs layout/src/main.rs
