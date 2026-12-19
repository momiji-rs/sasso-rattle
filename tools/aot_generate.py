"""Compile profiled register programs into a Rust rlib for the AOT driver."""
import json
import os
import subprocess as sp
from time import perf_counter_ns as now

from builtin_bench import BUILD, inputs, run

OUT = BUILD / "aot"
OPS = {1: "+", 2: "-", 3: "*", 4: "<", 5: ">", 6: "<=", 7: ">="}


def kernel(index, signature):
    size, *words = signature
    assert 0 < size <= 256
    code = [word.to_bytes(4, "little") for word in words]
    loops = {words[i] >> 16: i for i, (op, *_) in enumerate(code) if op == 11}
    lines = [f"fn k{index}(r: &mut [f64]) -> Option<usize> {{",
             f"if r.len() != {size} {{return None;}}", "let mut steps = 0usize;"]
    lines.extend(f"let mut v{i} = r[{i}];" for i in range(size))
    written = set()
    # The lowering emits structured @while and single-arm @if regions only.
    # Check fuel on each back edge and exit. All effects are still local.
    fuel = "if steps >= 100_000 {return None;}"
    stack = []
    for pc, (op, d, a, b) in enumerate(code):
        while stack and stack[-1] == ("if", pc):
            stack.pop()
            lines.append("}")
        if pc in loops:
            lines.append("loop {")
            stack.append(("test", loops[pc]))
        lines.append("steps += 1;")
        assert d < size
        if op <= 8:
            assert a < size and b < size
            if op == 8:
                rhs = f"v{a} != 0.0 && v{b} != 0.0"
            else:
                rhs = f"v{a} {OPS[op]} v{b}"
            if op >= 4:
                rhs = f"f64::from({rhs})"
            lines.append(f"v{d} = {rhs};")
        elif op == 9:
            assert a < size
            written.add(d)
            lines.append(f"v{d} = v{a};")
        elif op == 10:
            end = words[pc] >> 16
            assert pc < end <= len(code)
            if stack[-1] == ("test", end - 1):
                stack[-1] = ("loop", end - 1)
                lines.append(f"if v{d} == 0.0 {{break;}}")
            else:
                stack.append(("if", end))
                lines.append(f"if v{d} != 0.0 {{")
        else:
            assert op == 11 and stack.pop() == ("loop", pc)
            lines.extend((fuel, "}"))
    assert not stack
    lines.append(fuel)
    lines.extend(f"r[{d}] = v{d};" for d in sorted(written))
    lines.extend(("Some(steps)", "}"))
    return lines


def generate(programs):
    lines = ["#![allow(unused_mut, unused_assignments, unused_variables)]",
             "type Kernel = fn(&mut [f64]) -> Option<usize>;",
             "#[inline(never)]", "pub fn lookup(code: &[u32]) -> Option<Kernel> {", "match code {"]
    lines.extend(f"{list(sig)} => Some(k{i})," for i, sig in enumerate(programs))
    lines.extend(("_ => None,", "}", "}"))
    for i, sig in enumerate(programs):
        lines.extend(kernel(i, sig))
    return "\n".join(lines) + "\n"


def build(out):
    rustc = os.getenv("RUSTC", "rustc")
    paths = inputs()
    out.mkdir(exist_ok=True)
    source, lib = out / "kernels.rs", out / "libkernels.rlib"
    stats = {"rustc": sp.check_output([rustc, "--version"], text=True).strip(), "training": {}}
    programs = set()
    start = now()
    for name in ("bootstrap", "series", "loop_guards"):
        _, log = run(BUILD / "aot-collect", paths[name], "trace")
        traces = [tuple(json.loads(line[10:])) for line in log.splitlines() if line.startswith(b"AOT_TRACE ")]
        assert traces
        programs.update(traces)
        stats["training"][name] = len(traces)
    generated = now()
    source.write_text(generate(sorted(programs)))
    compiled = now()
    sp.run([rustc, "--edition=2021", "-O", "-Ccodegen-units=1", "-Cembed-bitcode=no",
            "--crate-type=rlib", "--crate-name=kernels", source, "-o", lib], check=True)
    finished = now()
    stats.update(kernels=len(programs), profile_ns=generated-start, generate_ns=compiled-generated,
                 rustc_ns=finished-compiled,
                 library_bytes=lib.stat().st_size)
    return stats


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    runs = [build(OUT) for _ in range(7)]
    (BUILD / "aot-cost.json").write_text(json.dumps(runs, indent=2) + "\n")
