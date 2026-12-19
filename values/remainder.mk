# Untimed decimal remainder differential, isolated from the layout benchmarks.
build/value-remainder-src/framework.rs: build/value-numeric-src/framework.rs tools/value_remainder.py
	$(PYTHON) tools/value_remainder.py
	touch $@

build/value-remainder: build/value-remainder-src/framework.rs rust-toolchain.toml
	$(EVAL_ENV) $(RUSTC) --edition=2021 -Copt-level=1 -Cpanic=abort $< -o $@

.PHONY: test-value-matrix
test-value-matrix: values build/value-remainder
	$(PYTHON) tools/value_matrix.py
