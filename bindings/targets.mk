build/binding-profile-src/framework.rs: build/positions-src/framework.rs tools/binding_profile.py
	$(PYTHON) tools/binding_profile.py

build/binding-profile: build/binding-profile-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $< -o $@

build/binding-src/framework.rs: build/positions-src/framework.rs tools/binding_source.py bindings/resolve.rs vm/slots.rs vm/slots.patch
	$(PYTHON) tools/binding_source.py

build/binding-run: build/binding-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O -Cpanic=abort -Ccodegen-units=1 $< -o $@

build/binding-spec: build/binding-src/framework.rs build/function-lib/libfunctions.rlib extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > build/binding-src/spec.rs
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::slots::configure(\&mode);/' extend/spec.rs >> build/binding-src/spec.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O build/binding-src/spec.rs -o $@

.PHONY: bindings test-bindings test-bindings-units test-bindings-spec bench-bindings process-bindings cpu-bindings
bindings: build/binding-run build/positions-run build/framework-stock
test-bindings: bindings build/binding-profile
	$(PYTHON) tools/binding_bench.py
test-bindings-spec: build/binding-spec build/positions-spec build/directory-spec
	$(PYTHON) tools/binding_spec.py
bench-bindings: bindings
	$(PYTHON) tools/binding_bench.py --bench $(BENCH_ARGS)
process-bindings: bindings
	BINDING_PROCESS=1 $(PYTHON) tools/binding_bench.py $(BENCH_ARGS)
cpu-bindings: bindings
	BINDING_CPU=1 $(PYTHON) tools/binding_bench.py $(BENCH_ARGS)
test-bindings-units: build/binding-src/framework.rs build/function-lib/libfunctions.rlib partial/checks.rs intrinsic/checks.rs bindings/checks.rs
	cat $< > build/binding-src/checks.rs
	echo 'use eval::slots as candidate; const CANDIDATES: &[&str] = &["small","wide","epoch","bucket"];' >> build/binding-src/checks.rs
	cat partial/checks.rs intrinsic/checks.rs bindings/checks.rs >> build/binding-src/checks.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --test build/binding-src/checks.rs -o build/test-binding
	build/test-binding -q

build/directory-src/framework.rs: build/binding-src/framework.rs tools/directory_source.py bindings/directory.rs
	$(PYTHON) tools/directory_source.py

build/directory-run: build/directory-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O -Cpanic=abort -Ccodegen-units=1 $< -o $@

build/directory-spec: build/directory-src/framework.rs build/function-lib/libfunctions.rlib extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > build/directory-src/spec.rs
	sed 's/selector::configure(\&mode);/selector::configure("direct"); eval::slots::configure(\&mode);/' extend/spec.rs >> build/directory-src/spec.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O build/directory-src/spec.rs -o $@

.PHONY: directory test-directory bench-directory process-directory cpu-directory test-directory-units
directory: bindings build/directory-run
test-directory: directory build/binding-profile
	$(PYTHON) tools/directory_bench.py
bench-directory: directory
	$(PYTHON) tools/directory_bench.py --bench $(BENCH_ARGS)
process-directory: directory
	BINDING_PROCESS=1 $(PYTHON) tools/directory_bench.py $(BENCH_ARGS)
cpu-directory: directory
	BINDING_CPU=1 $(PYTHON) tools/directory_bench.py $(BENCH_ARGS)
test-directory-units: build/directory-src/framework.rs build/function-lib/libfunctions.rlib partial/checks.rs intrinsic/checks.rs bindings/checks.rs
	cat $< > build/directory-src/checks.rs
	echo 'use eval::slots as candidate; const CANDIDATES: &[&str] = &["lazy","bind","write","expand"];' >> build/directory-src/checks.rs
	sed 's/run("base"/run("lazy"/g' partial/checks.rs intrinsic/checks.rs bindings/checks.rs >> build/directory-src/checks.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --test build/directory-src/checks.rs -o build/test-directory
	build/test-directory -q

.PHONY: test-binding-stress
test-binding-stress: directory
	$(PYTHON) tools/binding_stress.py

.PHONY: test-binding-depth bench-binding-depth
test-binding-depth: directory
	$(PYTHON) tools/binding_depth.py
bench-binding-depth: directory
	$(PYTHON) tools/binding_depth.py --bench $(BENCH_ARGS)
