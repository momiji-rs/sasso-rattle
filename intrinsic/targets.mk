build/intrinsic-src/framework.rs: build/recipe-src/framework.rs tools/intrinsic_source.py intrinsic/ops.rs
	$(PYTHON) tools/intrinsic_source.py

build/intrinsic-run: build/intrinsic-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O -Cpanic=abort -Ccodegen-units=1 $< -o $@

build/intrinsic-spec: build/intrinsic-src/framework.rs build/function-lib/libfunctions.rlib extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > build/intrinsic-src/spec.rs
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::intrinsic::configure(\&mode);/' extend/spec.rs >> build/intrinsic-src/spec.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O build/intrinsic-src/spec.rs -o $@

.PHONY: intrinsic test-intrinsic test-intrinsic-spec bench-intrinsic process-intrinsic test-intrinsic-units
intrinsic: build/intrinsic-run build/recipe-run build/framework-stock
test-intrinsic: intrinsic
	$(PYTHON) tools/intrinsic_bench.py
test-intrinsic-spec: build/intrinsic-spec build/recipe-spec build/positions-spec
	$(PYTHON) tools/intrinsic_spec.py
bench-intrinsic: intrinsic
	$(PYTHON) tools/intrinsic_bench.py --bench $(BENCH_ARGS)
process-intrinsic: intrinsic
	INTRINSIC_PROCESS=1 $(PYTHON) tools/intrinsic_bench.py $(BENCH_ARGS)

test-intrinsic-units: build/intrinsic-src/framework.rs build/function-lib/libfunctions.rlib partial/checks.rs intrinsic/checks.rs
	cat $< > build/intrinsic-src/checks.rs
	echo 'use eval::intrinsic as candidate; const CANDIDATES: &[&str] = &["dispatch","bind","names","ratio","keys","all"];' >> build/intrinsic-src/checks.rs
	cat partial/checks.rs intrinsic/checks.rs >> build/intrinsic-src/checks.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --test build/intrinsic-src/checks.rs -o build/test-intrinsic
	build/test-intrinsic -q

build/positions-src/framework.rs: build/intrinsic-src/framework.rs tools/positions_source.py intrinsic/positions.rs
	$(PYTHON) tools/positions_source.py

build/positions-run: build/positions-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O -Cpanic=abort -Ccodegen-units=1 $< -o $@

build/positions-spec: build/positions-src/framework.rs build/function-lib/libfunctions.rlib extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > build/positions-src/spec.rs
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::positions::configure(\&mode);/' extend/spec.rs >> build/positions-src/spec.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O build/positions-src/spec.rs -o $@

.PHONY: positions test-positions bench-positions process-positions test-positions-units
positions: intrinsic build/positions-run
test-positions: positions
	$(PYTHON) tools/positions_bench.py
bench-positions: positions
	$(PYTHON) tools/positions_bench.py --bench $(BENCH_ARGS)
process-positions: positions
	INTRINSIC_PROCESS=1 $(PYTHON) tools/positions_bench.py $(BENCH_ARGS)

test-positions-units: build/positions-src/framework.rs build/function-lib/libfunctions.rlib partial/checks.rs intrinsic/checks.rs
	cat $< > build/positions-src/checks.rs
	echo 'use eval::positions as candidate; const CANDIDATES: &[&str] = &["index"];' >> build/positions-src/checks.rs
	sed 's/run("base"/run("scan"/g' partial/checks.rs intrinsic/checks.rs >> build/positions-src/checks.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --test build/positions-src/checks.rs -o build/test-positions
	build/test-positions -q

.PHONY: cpu-intrinsic
cpu-intrinsic: positions
	$(PYTHON) tools/intrinsic_cpu.py $(BENCH_ARGS)
