export PATH := $(HOME)/.cargo/bin:$(PATH)
export BAZEL ?= $(abspath ../../rattle/rattle/build/bazel)
export RUSTC ?= rustc
PYTHON ?= python3
RUSTFLAGS := --edition=2021 -O -Cpanic=abort -Clto=thin -Ccodegen-units=1
INPUTS := $(foreach group,large gate,$(addprefix build/$(group).,s u v r n e))
GENERATED := replay/src/kernels.rs layout/src/main.rs numbers/src/kernels.rs

.PHONY: test bench build proof mutation prepare layout clean numbers bench-numbers

test: build numbers parser evaluator
	$(PYTHON) tools/run.py
	$(PYTHON) tools/dimensions.py
	$(PYTHON) tools/parser_bench.py
	$(PYTHON) tools/eval_bench.py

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
	rm -rf build parsebench/src/upstream evalbench/src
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
	touch build/parser-inputs/corpus/generated/large.scss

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

.PHONY: evaluator bench-eval parity-eval

EVAL_SRC := build/eval-upstream/src/main.rs
EVAL_ENV := CARGO_PKG_VERSION=0.23.3 CARGO_MANIFEST_DIR=$(abspath build/eval-upstream)

$(EVAL_SRC) evalbench/src/main.rs build/eval-inputs/generated/large.scss &: tools/eval_source.py tools/eval_driver.rs tools/prepare.py
	$(PYTHON) tools/eval_source.py
	touch build/eval-inputs/generated/large.scss

build/eval-rust: $(EVAL_SRC) rust-toolchain.toml Makefile
	$(EVAL_ENV) $(RUSTC) $(RUSTFLAGS) $< -o $@

build/eval-arena: $(EVAL_SRC) rust-toolchain.toml Makefile
	$(EVAL_ENV) $(RUSTC) $(RUSTFLAGS) --cfg 'feature="arena"' $< -o $@

build/eval-port: evalbench/src/main.rs rust-toolchain.toml Makefile
	$(RUSTC) $(RUSTFLAGS) $< -o $@

evaluator: build/eval-rust build/eval-arena build/eval-port build/eval-inputs/generated/large.scss
	$(BAZEL) build //evalbench

bench-eval: evaluator
	$(PYTHON) tools/eval_bench.py --bench $(BENCH_ARGS)

parity-eval: evaluator
	DART_PARITY=1 $(PYTHON) tools/eval_bench.py

include runtime/targets.mk
include vm/targets.mk
include builtins/targets.mk
include incremental/targets.mk
include rules/targets.mk
include modules/targets.mk
include templates/targets.mk
include values/targets.mk
include values/numeric.mk
include values/remainder.mk
include aot/targets.mk
include functions/targets.mk
include output/targets.mk
include extend/targets.mk
include storage/targets.mk
include partial/targets.mk
include intrinsic/targets.mk
include bindings/targets.mk
include audit/targets.mk
include reuse/targets.mk
include early/targets.mk
include fusion/targets.mk
include dispatch/targets.mk
include dimensions/targets.mk
include hotspots/targets.mk
include lists/targets.mk
include plans/targets.mk
include pathmemo/targets.mk
include dependencies/targets.mk
include profile32/targets.mk
include licm/targets.mk
include shades/targets.mk
include contrast/targets.mk
include scan/targets.mk
include tailguard/targets.mk
include profile38/targets.mk
include segments/targets.mk
include finish/targets.mk
include arguments/targets.mk
include splice/targets.mk
include utility/targets.mk
include leaf/targets.mk
include prune/targets.mk
include profile46/targets.mk
include coverage/targets.mk
include reads/targets.mk
include callcost/targets.mk
include writeidx/targets.mk
include passargs/targets.mk
include chains/targets.mk
include truth/targets.mk
include branch/targets.mk
include units/targets.mk
include chroma/targets.mk
include adaptive/targets.mk
