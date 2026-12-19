.PHONY: vm test-vm bench-vm test-vm-units
VM_PATCH := tools/vm_source.py vm/slots.patch vm/slots.rs vm/tape.patch vm/tape.rs vm/registers.rs
VM_ENGINES := slots tape registers combined
VM_SOURCES := $(foreach engine,$(VM_ENGINES),build/$(engine)-src/lib.rs) \
              build/vm-src/counts.rs build/registers-src/counts.rs
VM_BINS := $(addprefix build/vm-,$(VM_ENGINES))

$(VM_SOURCES) &: $(EVAL_SRC) $(VM_PATCH) runtime/framework.rs
	$(PYTHON) tools/vm_source.py
	touch $(VM_SOURCES)

$(VM_BINS): build/vm-%: build/%-src/lib.rs runtime/framework.rs vm/targets.mk rust-toolchain.toml
	cat $< runtime/framework.rs > build/$*-src/framework.rs
	$(EVAL_ENV) $(RUSTC) $(RUSTFLAGS) build/$*-src/framework.rs -o $@

build/vm-counts build/registers-counts: build/%-counts: build/%-src/counts.rs vm/targets.mk rust-toolchain.toml
	$(EVAL_ENV) $(RUSTC) --edition=2021 -Copt-level=1 -Cpanic=abort --cfg vm_counts $< -o $@

vm: build/framework-stock $(VM_BINS) build/vm-counts build/registers-counts build/eval-inputs/generated/large.scss

test-vm: vm
	$(PYTHON) tools/vm_bench.py
	$(PYTHON) tools/vm_matrix.py

bench-vm: vm
	$(PYTHON) tools/vm_bench.py --bench $(BENCH_ARGS)

test-vm-units: $(VM_SOURCES)
	@set -e; for engine in $(VM_ENGINES); do \
		$(EVAL_ENV) $(RUSTC) --edition=2021 --test build/$$engine-src/lib.rs -o build/test-$$engine; \
		build/test-$$engine -q; \
	done
