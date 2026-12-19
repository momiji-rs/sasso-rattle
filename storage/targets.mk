build/storage-%-meter: build/%-src/framework.rs tools/storage_meter.py storage/meter.rs values/census.rs build/function-lib/libfunctions.rlib
	$(PYTHON) tools/storage_meter.py $*
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O -Cpanic=abort build/storage-$*-meter-src/framework.rs -o $@

build/storage-%-src/framework.rs: build/extend-direct-src/framework.rs tools/storage_source.py tools/storage_pairs.py tools/storage_freeze.py storage/freeze.rs
	$(PYTHON) tools/storage_source.py $*

.PRECIOUS: build/storage-%-src/framework.rs
build/storage-%-run: build/storage-%-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O -Cpanic=abort -Ccodegen-units=1 $< -o $@

STORAGE_VARIANTS := pairs narrow both freeze combined
STORAGE_ALL := $(STORAGE_VARIANTS) once pool
STORAGE_BINS := $(foreach v,$(STORAGE_VARIANTS),build/storage-$(v)-run)
STORAGE_METERS := build/storage-extend-direct-meter $(foreach v,$(STORAGE_ALL),build/storage-storage-$(v)-meter)

build/storage-%-spec: build/storage-%-src/framework.rs build/function-lib/libfunctions.rlib extend/spec.rs
	sed '/^fn main() {/,/^}/d' $< > build/storage-$*-src/spec.rs
	cat extend/spec.rs >> build/storage-$*-src/spec.rs
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) -O build/storage-$*-src/spec.rs -o $@

.PHONY: storage test-storage-units test-storage-spec test-storage profile-storage bench-storage process-storage
storage: build/extend-direct build/framework-stock $(STORAGE_BINS)

test-storage-spec: build/extend-spec $(foreach v,$(STORAGE_ALL),build/storage-$(v)-spec)
	$(PYTHON) tools/storage_spec.py

test-storage-units: build/storage-combined-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --test $< -o build/test-storage
	build/test-storage -q

test-storage: storage-follow
	$(PYTHON) tools/storage_bench.py

profile-storage: build/extend-direct $(STORAGE_METERS)
	$(PYTHON) tools/storage_profile.py

bench-storage: storage
	$(PYTHON) tools/storage_bench.py --bench $(BENCH_ARGS)

process-storage: storage
	$(PYTHON) tools/storage_process.py $(BENCH_ARGS)

build/storage-pool-src/framework.rs: build/storage-combined-src/framework.rs storage/pool.rs tools/storage_pool.py
	$(PYTHON) tools/storage_pool.py

.PHONY: test-storage-pool-units
test-storage-pool-units: build/storage-pool-src/framework.rs build/function-lib/libfunctions.rlib
	$(EVAL_ENV) $(RUSTC) $(FUNCTION_FLAGS) --test $< -o build/test-storage-pool
	build/test-storage-pool -q

build/storage-once-src/framework.rs: build/storage-freeze-src/framework.rs tools/storage_once.py
	$(PYTHON) tools/storage_once.py

.PHONY: storage-follow bench-storage-follow process-storage-follow
storage-follow: storage build/storage-once-run build/storage-pool-run
bench-storage-follow: storage-follow
	$(PYTHON) tools/storage_follow.py --bench $(BENCH_ARGS)
process-storage-follow: storage-follow
	$(PYTHON) tools/storage_follow.py $(BENCH_ARGS)
