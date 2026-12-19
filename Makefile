export PATH := $(HOME)/.cargo/bin:$(PATH)
export BAZEL ?= $(abspath ../../rattle/rattle/build/bazel)
export RUSTC ?= rustc
PYTHON ?= python3
RUSTFLAGS := --edition=2021 -O -Cpanic=abort -Clto=thin -Ccodegen-units=1
INPUTS := $(foreach group,large gate,$(addprefix build/$(group).,s u v r n e))
GENERATED := replay/src/kernels.rs layout/src/main.rs numbers/src/kernels.rs

.PHONY: test bench build proof mutation prepare layout clean numbers bench-numbers

test: build numbers parser
	$(PYTHON) tools/run.py
	$(PYTHON) tools/dimensions.py
	$(PYTHON) tools/parser_bench.py

bench: build
	$(PYTHON) tools/run.py --bench $(BENCH_ARGS)

proof:
	$(BAZEL) build //selector //rounding //cursor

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
	rm -rf build parsebench/src/upstream
	rm -f $(GENERATED)

numbers: prepare build/numbers
	$(BAZEL) build //numbers //numbers:numbers_proved

build/numbers: numbers/src/main.rs numbers/src/kernels.rs rust-toolchain.toml Makefile
	$(RUSTC) $(RUSTFLAGS) $< -o $@

bench-numbers: numbers
	$(PYTHON) tools/dimensions.py --bench $(BENCH_ARGS)

.PHONY: parser bench-parser parser-source

PARSER_GENERATED := parsebench/src/upstream/ast.rs build/parser-inputs/corpus/generated/large.scss
parser-source: $(PARSER_GENERATED)

$(PARSER_GENERATED) &: tools/parser_source.py tools/prepare.py
	$(PYTHON) tools/parser_source.py

build/parse-rust build/parse-arena &: parsebench/src/main.rs $(PARSER_GENERATED) rust-toolchain.toml Makefile
	$(RUSTC) $(RUSTFLAGS) $< -o build/parse-rust
	$(RUSTC) $(RUSTFLAGS) --cfg 'feature="arena"' $< -o build/parse-arena

parser: build/parse-rust build/parse-arena
	$(BAZEL) build //parsebench //parsebench:parsebench_proved

bench-parser: parser
	$(PYTHON) tools/parser_bench.py --bench $(BENCH_ARGS)

.PHONY: profile-parser
profile-parser: parser-source
	$(PYTHON) tools/parser_profile.py
