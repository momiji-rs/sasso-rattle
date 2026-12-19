AUDIT_FLAGS := -O -Cpanic=abort -Ccodegen-units=1
AUDIT_BINS := $(foreach version,stock current,$(foreach kind,stack meter,build/audit-$(version)-$(kind)))
$(AUDIT_BINS): build/audit-%: tools/audit_source.py audit/traffic.rs audit/targets.mk build/directory-src/framework.rs build/function-lib/libfunctions.rlib runtime/framework.rs
	$(PYTHON) tools/audit_source.py $(subst -, ,$*)
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) $(AUDIT_FLAGS) $(if $(findstring stack,$*),-Cforce-frame-pointers=yes) $@-src/framework.rs -o $@

build/audit-stock: build/framework-stock audit/targets.mk
	$(EVAL_ENV) $(RUSTC) --edition=2021 $(AUDIT_FLAGS) build/eval-upstream/src/framework.rs -o $@

.PHONY: audit
audit: $(AUDIT_BINS) build/audit-stock build/directory-run

.PHONY: test-audit
test-audit: audit
	$(PYTHON) tools/audit_inputs.py
