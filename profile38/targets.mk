build/audit-tailguard-stack build/audit-tailguard-meter: build/audit-tailguard-%: build/tailguard-src/framework.rs tools/audit_source.py audit/traffic.rs audit/targets.mk build/function-lib/libfunctions.rlib
	$(PYTHON) tools/audit_source.py tailguard $*
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(AUDIT_FLAGS) --cfg after_cache $(if $(findstring stack,$*),-Cforce-frame-pointers=yes) $@-src/framework.rs -o $@

build/profile32-tailguard-owners: build/tailguard-src/framework.rs tools/profile38.py tools/profile32_owners.py profile32/owner.rs build/function-lib/libfunctions.rlib
	$(PYTHON) tools/profile38.py --instrument
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort --cfg after_cache build/profile32-tailguard-src/framework.rs -o $@

.PHONY: profile38 test-profile38 bench-profile38
profile38: build/audit-stock build/pathmemo-run build/tailguard-run build/audit-pathmemo-stack build/audit-tailguard-stack
test-profile38: profile38 build/audit-pathmemo-meter build/audit-tailguard-meter build/profile32-pathmemo-owners build/profile32-tailguard-owners build/framework-stock
	$(PYTHON) tools/profile38.py
bench-profile38: profile38
	$(PYTHON) tools/profile38.py --bench $(BENCH_ARGS)

build/profile38-before: build/audit-pathmemo-stack
build/profile38-after: build/audit-tailguard-stack
build/profile38-before build/profile38-after: build/profile38-%: tools/profile38_focus.py tools/profile32_focus.py
	$(PYTHON) tools/profile38_focus.py --instrument $*
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(AUDIT_FLAGS) --cfg after_cache -Cforce-frame-pointers=yes $@-src/framework.rs -o $@

.PHONY: bench-profile38-focus
bench-profile38-focus: build/profile38-before build/profile38-after build/audit-stock
	$(PYTHON) tools/profile38_focus.py --bench $(BENCH_ARGS)

build/profile38-extend-stack build/profile38-extend-meter: build/profile38-extend-%: build/audit-tailguard-% tools/profile38_extend.py
	$(PYTHON) tools/profile38_extend.py --instrument $*
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(AUDIT_FLAGS) --cfg after_cache $(if $(findstring stack,$*),-Cforce-frame-pointers=yes) $@-src/framework.rs -o $@

.PHONY: bench-profile38-extend
bench-profile38-extend: build/profile38-extend-stack build/profile38-extend-meter build/tailguard-run
	$(PYTHON) tools/profile38_extend.py --bench $(BENCH_ARGS)
