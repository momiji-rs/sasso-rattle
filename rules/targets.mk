.PHONY: rules test-rules test-rules-units bench-rules
RULE_PATCH := tools/rule_source.py rules/plan.rs rules/session.rs rules/driver.rs

build/rules-src/bench.rs: build/edit-hybrid-src/bench.rs $(RULE_PATCH)
	$(PYTHON) tools/rule_source.py
	touch $@

build/rules-fast: build/rules-src/bench.rs rules/targets.mk rust-toolchain.toml
	$(EVAL_ENV) $(RUSTC) $(RUSTFLAGS) $< -o $@

build/rules-debug: build/rules-src/bench.rs rules/targets.mk rust-toolchain.toml
	$(EVAL_ENV) $(RUSTC) --edition=2021 -Cpanic=abort $< -o $@

rules: build/framework-stock build/rules-fast

test-rules: rules
	$(PYTHON) tools/rule_bench.py

test-rules-units: build/rules-src/bench.rs
	$(EVAL_ENV) $(RUSTC) --edition=2021 --test $< -o build/test-rules
	build/test-rules -q

bench-rules: rules
	$(PYTHON) tools/rule_bench.py --bench $(BENCH_ARGS)
