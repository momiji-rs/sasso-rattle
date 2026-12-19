"""Compile validated whole-function IR to a static Rust archive."""
import json
import os
import subprocess as sp
from time import perf_counter_ns as now

from builtin_bench import BUILD, ROOT, inputs, run

OUT = BUILD / "function-lib"
OPS = {1: "+", 2: "-", 3: "*", 4: "<", 5: ">", 6: "<=", 7: ">=", 20: "/"}
FUEL = "if fuel == 0 {return None;} fuel -= 1;"


def kernel(index, signature):
    size, *words = signature
    assert 0 < size <= 96 and len(words) <= 512
    lines = [f"fn f{index}(r:&mut [f64], eq:fn(f64,f64)->bool)->Option<f64>{{",
             f"if r.len() != {size} {{return None;}}", "let mut fuel = 10_000u32;"]
    lines.extend(f"let mut v{i}=r[{i}];" for i in range(size))
    depth = 0
    for word in words:
        op, d, a, b = word.to_bytes(4, "little")
        assert max(d, a, b) < size
        if op in OPS:
            rhs = f"v{a} {OPS[op]} v{b}"
            if 4 <= op <= 7:
                rhs = f"f64::from({rhs})"
            lines.append(f"v{d} = {rhs};")
        elif op in (8, 18):
            logic = "&&" if op == 8 else "||"
            lines.append(f"v{d}=f64::from(v{a} != 0.0 {logic} v{b} != 0.0);")
        elif op == 9:
            lines.append(f"v{d}=v{a};")
        elif op == 10:
            lines.append("loop {")
            depth += 1
        elif op == 11:
            lines.append(f"if v{d} == 0.0 {{break;}}")
            lines.append(FUEL)
        elif op == 12:
            depth -= 1
            assert depth >= 0
            lines.append("}")
        elif op == 13:
            lines.append(f"if v{d} != 0.0 {{")
            depth += 1
        elif op == 14:
            lines.append("} else {")
        elif op == 15:
            lines.append("return None;")
        elif op == 16:
            lines.append(f"v{d}=v{a}.abs();")
        elif op in (17, 24):
            neg = "!" if op == 24 else ""
            lines.append(f"v{d}=f64::from({neg}eq(v{a},v{b}));")
        elif op == 19:
            lines.append(f"v{d}= -v{a};")
        elif op == 21:
            lines.append(f"if v{a}.fract()!=0.0 || !(1.0..=10000.0).contains(&v{a}) {{return None;}}")
            lines.append(f"for i in 1..=v{a} as u32 {{v{d}=f64::from(i);")
            lines.append(FUEL)
            depth += 1
        elif op == 23:
            lines.append(f"return Some(v{d});")
        else:
            raise ValueError(op)
    assert depth == 0
    return lines + ["None", "}"]


def generate(programs):
    lines = ["#![allow(unused_mut, unused_assignments, unused_variables, unreachable_code)]",
             "type Native=fn(&mut [f64],fn(f64,f64)->bool)->Option<f64>;",
             "pub fn lookup(code:&[u32])->Option<Native>{ match code {"]
    lines.extend(f"{list(sig)} => Some(f{i})," for i, sig in enumerate(programs))
    lines.extend(("_=>None,", "}", "}"))
    for i, sig in enumerate(programs):
        lines.extend(kernel(i, sig))
    return "\n".join(lines) + "\n"


def build():
    paths = inputs()
    paths.update(scalar=ROOT / "functions/scalar.scss", train=ROOT / "functions/train.scss")
    programs = set()
    counts = {}
    start = now()
    for name in ("bootstrap", "bulma", "repeat", "series", "loop_guards", "scalar", "train"):
        _, log = run(BUILD / "function-collect", paths[name], "call")
        traces = [tuple(json.loads(s[12:])) for s in log.splitlines() if s.startswith(b"FUNCTION_IR ")]
        assert traces, name
        programs.update(traces)
        counts[name] = len(traces)
    generated = now()
    source, lib = OUT / "functions.rs", OUT / "libfunctions.rlib"
    source.write_text(generate(sorted(programs)))
    compiled = now()
    sp.run([os.getenv("RUSTC", "rustc"), "--edition=2021", "-O", "-Ccodegen-units=1",
            "-Cembed-bitcode=no", "--crate-type=rlib", "--crate-name=functions", source, "-o", lib],
           check=True)
    return dict(training=counts, programs=len(programs), profile_ns=generated-start,
                generate_ns=compiled-generated, rustc_ns=now()-compiled, archive_bytes=lib.stat().st_size)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    OUT.mkdir(exist_ok=True)
    (BUILD / "function-cost.json").write_text(json.dumps([build() for _ in range(5)], indent=2) + "\n")
