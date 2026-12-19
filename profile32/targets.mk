PROFILE32_BINS := $(foreach v,dimensions pathmemo,$(foreach kind,stack meter,build/audit-$(v)-$(kind)))
build/audit-pathmemo-stack build/audit-pathmemo-meter: build/audit-pathmemo-%: build/pathmemo-src/framework.rs tools/audit_source.py audit/traffic.rs audit/targets.mk build/function-lib/libfunctions.rlib
	$(PYTHON) tools/audit_source.py pathmemo $*
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(AUDIT_FLAGS) --cfg after_cache $(if $(findstring stack,$*),-Cforce-frame-pointers=yes) $@-src/framework.rs -o $@

.PHONY: profile32 test-profile32 bench-profile32
profile32: $(PROFILE32_BINS) build/dimensions-single-run build/pathmemo-run build/audit-stock
test-profile32: profile32
	$(PYTHON) tools/profile32.py
bench-profile32: profile32
	$(PYTHON) tools/profile32.py --bench $(BENCH_ARGS)

build/profile32-dimensions-owners build/profile32-pathmemo-owners: build/profile32-%-owners: build/%-src/framework.rs tools/profile32_owners.py profile32/owner.rs build/function-lib/libfunctions.rlib
	$(PYTHON) tools/profile32_owners.py $*
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -Copt-level=1 -Cpanic=abort $(if $(filter pathmemo,$*),--cfg after_cache,--cfg single) build/profile32-$*-src/framework.rs -o $@

.PHONY: test-profile32-owners
test-profile32-owners: build/profile32-pathmemo-owners build/profile32-dimensions-owners build/pathmemo-run build/dimensions-single-run
	$(PYTHON) tools/profile32_owners.py

build/profile32-marked: build/audit-pathmemo-stack tools/profile32_focus.py
	$(PYTHON) tools/profile32_focus.py --instrument
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(AUDIT_FLAGS) --cfg after_cache -Cforce-frame-pointers=yes build/profile32-marked-src/framework.rs -o $@

.PHONY: bench-profile32-focus
bench-profile32-focus: build/profile32-marked build/audit-stock
	$(PYTHON) tools/profile32_focus.py --bench $(BENCH_ARGS)
