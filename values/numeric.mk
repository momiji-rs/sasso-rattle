build/value-numeric-src/framework.rs: build/value-small-src/framework.rs values/numeric.rs tools/value_numeric.py
	$(PYTHON) tools/value_numeric.py
	touch $@

build/value-numeric: build/value-numeric-src/framework.rs values/numeric.mk rust-toolchain.toml
	$(EVAL_ENV) $(RUSTC) $(RUSTFLAGS) $< -o $@

build/value-numeric-counts: build/value-numeric-src/framework.rs values/numeric.mk
	$(EVAL_ENV) $(RUSTC) --edition=2021 -Copt-level=1 -Cpanic=abort --cfg numeric_counts build/value-numeric-src/counts.rs -o $@

values: build/value-numeric build/value-numeric-counts

test-values-units: test-numeric-units
.PHONY: test-numeric-units
test-numeric-units: build/value-numeric-src/framework.rs
	$(EVAL_ENV) $(RUSTC) --edition=2021 --test build/value-numeric-src/lib.rs -o build/test-value-numeric
	build/test-value-numeric -q
