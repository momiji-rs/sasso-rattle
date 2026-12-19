.PHONY: builtins test-builtins test-builtins-units bench-builtins
CALL_ENGINES := direct memo both hybrid
CALL_INPUTS := tools/builtin_source.py tools/vm_source.py vm/registers.rs builtins/direct.rs builtins/memo.rs builtins/probes.rs runtime/framework.rs
CALL_SRCS := build/calls-src/calls.rs $(foreach name,$(CALL_ENGINES),build/builtin-$(name)-src/counts.rs)
CALL_TIMED := $(addprefix build/builtin-,$(CALL_ENGINES))
CALL_COUNTS := $(addsuffix -counts,$(CALL_TIMED))

$(CALL_SRCS) &: $(EVAL_SRC) $(CALL_INPUTS)
	$(PYTHON) tools/builtin_source.py
	touch $(CALL_SRCS)

$(CALL_TIMED): build/builtin-%: build/builtin-%-src/counts.rs builtins/targets.mk rust-toolchain.toml
	cat build/builtin-$*-src/lib.rs runtime/framework.rs > build/builtin-$*-src/framework.rs
	$(EVAL_ENV) $(RUSTC) $(RUSTFLAGS) build/builtin-$*-src/framework.rs -o $@

$(CALL_COUNTS): build/builtin-%-counts: build/builtin-%-src/counts.rs builtins/targets.mk rust-toolchain.toml
	$(EVAL_ENV) $(RUSTC) --edition=2021 -Copt-level=1 -Cpanic=abort --cfg call_counts $< -o $@

build/calls: build/calls-src/calls.rs builtins/targets.mk rust-toolchain.toml
	$(EVAL_ENV) $(RUSTC) --edition=2021 -Copt-level=1 -Cpanic=abort $< -o $@

builtins: build/framework-stock build/calls $(CALL_TIMED) $(CALL_COUNTS) build/eval-inputs/generated/large.scss

test-builtins: builtins
	$(PYTHON) tools/builtin_bench.py

bench-builtins: builtins
	$(PYTHON) tools/builtin_bench.py --bench $(BENCH_ARGS)

test-builtins-units: $(CALL_SRCS)
	@set -e; for engine in $(CALL_ENGINES); do \
		$(EVAL_ENV) $(RUSTC) --edition=2021 --test build/builtin-$$engine-src/lib.rs -o build/test-builtin-$$engine; \
		build/test-builtin-$$engine -q; \
	done
