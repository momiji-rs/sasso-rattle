.PHONY: values test-values test-values-units bench-values
VALUE_ENGINES := wide middle small
VALUE_SRCS := $(foreach e,base counts $(VALUE_ENGINES),build/value-$(e)-src/framework.rs)
VALUE_BINS := $(addprefix build/value-,$(VALUE_ENGINES))
VALUE_SIZES := $(addprefix build/value-size-,base $(VALUE_ENGINES))

build/value-wide-src/framework.rs build/value-middle-src/framework.rs build/value-small-src/framework.rs: values/color.patch
build/value-middle-src/framework.rs build/value-small-src/framework.rs: values/slash.patch
build/value-small-src/framework.rs: values/rare.patch
build/value-counts-src/framework.rs: values/census.rs

$(VALUE_SRCS): build/value-%-src/framework.rs: tools/value_source.py build/template-plan-src/framework.rs values/size.rs
	$(PYTHON) tools/value_source.py $*

$(VALUE_BINS): build/value-%: build/value-%-src/framework.rs values/targets.mk rust-toolchain.toml
	$(EVAL_ENV) $(RUSTC) $(RUSTFLAGS) $< -o $@

$(VALUE_SIZES): build/value-size-%: build/value-%-src/framework.rs values/targets.mk rust-toolchain.toml
	$(EVAL_ENV) $(RUSTC) --edition=2021 build/value-$*-src/size.rs -o $@

build/value-counts: build/value-counts-src/framework.rs values/targets.mk
	$(EVAL_ENV) $(RUSTC) --edition=2021 -Copt-level=1 -Cpanic=abort --cfg call_counts build/value-counts-src/counts.rs -o $@

values: build/framework-stock build/template-plan build/value-counts $(VALUE_BINS) $(VALUE_SIZES)

test-values: values
	$(PYTHON) tools/value_bench.py

test-values-units: $(VALUE_SRCS)
	@set -e; for e in $(VALUE_ENGINES); do \
		$(EVAL_ENV) $(RUSTC) --edition=2021 --test build/value-$$e-src/lib.rs -o build/test-value-$$e; \
		build/test-value-$$e -q; done

bench-values: values
	$(PYTHON) tools/value_bench.py --bench $(BENCH_ARGS)
