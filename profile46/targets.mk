PROFILE46_CFG := $(ARG_CFG) $(SPLICE_FLAGS_append) $(UTILITY_FLAGS_stable) $(LEAF_FLAGS_join) $(PRUNE_FLAGS_stream)
PROFILE46_STACK := $(FUNCTION_FLAGS) $(AUDIT_FLAGS) $(PROFILE46_CFG) -Cforce-frame-pointers=yes

build/audit-prune-stack-src/framework.rs: build/prune-src/framework.rs tools/audit_source.py
	$(PYTHON) tools/audit_source.py prune stack
build/audit-prune-stack: build/audit-prune-stack-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(PROFILE46_STACK) $< -o $@

build/profile32-prune-owners: build/prune-src/framework.rs tools/profile46.py tools/profile32_owners.py profile32/owner.rs build/function-lib/libfunctions.rlib
	$(PYTHON) tools/profile46.py --instrument
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(PROFILE46_CFG) build/profile32-prune-src/framework.rs -o $@

.PHONY: profile46 test-profile46 bench-profile46
profile46: build/audit-stock build/tailguard-run build/prune-stream-run build/audit-tailguard-stack build/audit-prune-stack
test-profile46: profile46 build/audit-tailguard-meter build/prune-stream-meter build/profile32-tailguard-owners build/profile32-prune-owners build/framework-stock
	$(PYTHON) tools/profile46.py
bench-profile46: profile46
	$(PYTHON) tools/profile46.py --bench $(BENCH_ARGS)

build/profile46-after: build/audit-prune-stack-src/framework.rs tools/profile46_focus.py tools/profile32_focus.py build/function-lib/libfunctions.rlib
	$(PYTHON) tools/profile46_focus.py --instrument after
	$(EVAL_ENV) $(RUSTC) $(PROFILE46_STACK) $@-src/framework.rs -o $@
.PHONY: bench-profile46-focus
bench-profile46-focus: build/profile38-after build/profile46-after build/audit-stock build/audit-prune-stack
	$(PYTHON) tools/profile46_focus.py --bench $(BENCH_ARGS)

build/profile46-extend-stack build/profile46-extend-meter: build/profile46-extend-%: build/audit-prune-%-src/framework.rs tools/profile46_extend.py build/function-lib/libfunctions.rlib
	$(PYTHON) tools/profile46_extend.py --instrument $*
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(AUDIT_FLAGS) $(PROFILE46_CFG) $(if $(findstring stack,$*),-Cforce-frame-pointers=yes) $@-src/framework.rs -o $@

.PHONY: bench-profile46-extend
bench-profile46-extend: build/profile46-extend-stack build/profile46-extend-meter build/prune-stream-run build/audit-prune-stack
	$(PYTHON) tools/profile46_extend.py --bench $(BENCH_ARGS)

build/profile46-trim: build/prune-src/framework.rs tools/profile46_trim.py build/function-lib/libfunctions.rlib
	$(PYTHON) tools/profile46_trim.py --instrument
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(PROFILE46_CFG) build/profile46-trim-src/framework.rs -o $@
.PHONY: test-profile46-trim
test-profile46-trim: build/profile46-trim build/prune-stream-run
	$(PYTHON) tools/profile46_trim.py
