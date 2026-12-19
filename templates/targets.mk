.PHONY: templates test-templates test-templates-units bench-templates
TEMPLATE_ENGINES := inline plan combined
TEMPLATE_SRCS := $(foreach e,$(TEMPLATE_ENGINES),build/template-$(e)-src/framework.rs)
TEMPLATE_BINS := $(addprefix build/template-,$(TEMPLATE_ENGINES))

build/template-plan-src/framework.rs build/template-combined-src/framework.rs: templates/plan.rs

$(TEMPLATE_SRCS): build/template-%-src/framework.rs: tools/template_source.py build/builtin-hybrid-src/counts.rs
	$(PYTHON) tools/template_source.py $*

$(TEMPLATE_BINS): build/template-%: build/template-%-src/framework.rs templates/targets.mk rust-toolchain.toml
	$(EVAL_ENV) $(RUSTC) $(RUSTFLAGS) $< -o $@

build/template-counts: build/template-plan-src/framework.rs templates/targets.mk
	$(EVAL_ENV) $(RUSTC) --edition=2021 -Copt-level=1 -Cpanic=abort --cfg call_counts $(@D)/template-plan-src/counts.rs -o $@

templates: build/framework-stock build/builtin-hybrid $(TEMPLATE_BINS) build/template-counts

test-templates: templates
	$(PYTHON) tools/template_bench.py

test-templates-units: build/template-combined-src/framework.rs
	$(EVAL_ENV) $(RUSTC) --edition=2021 --test build/template-combined-src/lib.rs -o build/test-templates
	build/test-templates -q

bench-templates: templates
	$(PYTHON) tools/template_bench.py --bench $(BENCH_ARGS)
