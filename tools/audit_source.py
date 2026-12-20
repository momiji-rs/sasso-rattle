"""Generate independent stack-sampling and counter builds of both compilers."""
import re
import shutil
import sys

from builtin_source import BUILD, ROOT, replace

# The innermost matching boundary owns the sample or allocation.
BOUNDARIES = {
    "framework.rs": {"compile": "pipeline", "compile_inner": "pipeline"},
    "parser/mod.rs": {"parse_inner": "parse"},
    "emit.rs": {"emit": "emit"},
    "eval/mod.rs": {
        "validate_declarations": "validate", "eval_sheet": "statements", "exec": "statements",
        "eval_style_rule": "rules", "eval_decl": "declarations", "eval_custom_decl": "declarations",
    },
    "eval/modules.rs": {"apply_extends": "extend", "load_module": "modules"},
    "eval/expr.rs": {"eval_expr_inner": "expressions"},
    "eval/meta.rs": {"eval_builtin_module_call": "builtins"},
    "builtins/mod.rs": {"call_dispatched": "builtins", "call_module": "builtins"},
    "eval/control_flow.rs": {
        "call_function": "functions", "run_fn_body": "function_body",
        "exec_include": "mixins", "run_mixin": "mixins",
        "eval_call_args_inner": "arguments", "bind_evaled_into_scope": "bindings",
    },
    "eval/scope.rs": {"enter_callable": "bindings", "leave_callable": "bindings"},
}
METHODS = {name: group for entries in BOUNDARIES.values() for name, group in entries.items()}
GROUPS = list(dict.fromkeys(METHODS.values()))


def generate(version, meter):
    label = "meter" if meter else "stack"
    dest = BUILD / f"audit-{version}-{label}-src"
    source = BUILD / {"stock": "eval-upstream/src", "current": "directory-src",
                      "dimensions": "dimensions-src", "lists": "lists-src",
                      "pathmemo": "pathmemo-src", "tailguard": "tailguard-src",
                      "segments": "segments-src", "finish-reuse": "finish-reuse-src",
                      "finish-direct": "finish-direct-src", "arg-scratch": "arg-scratch-src",
                      "arguments": "arguments-src", "splice": "splice-src", "utility": "utility-src",
                      "leaf": "leaf-src", "prune": "prune-src", "coverage": "coverage-src",
                      "coverage-names": "coverage-names-src", "reads": "reads-src",
                      "callcost": "callcost-src", "writeidx": "writeidx-src",
                      "units": "units-src", "chroma": "chroma-src", "adaptive": "adaptive-src",
                      "passargs": "passargs-src", "truth": "truth-src", "chains": "chains-src"}[version]
    shutil.copytree(source, dest, dirs_exist_ok=True)
    if version == "stock":
        (dest / "framework.rs").write_text((source / "lib.rs").read_text() +
                                           (ROOT / "runtime/framework.rs").read_text())
    for file, methods in BOUNDARIES.items():
        path = dest / file
        text = path.read_text()
        for method, group in methods.items():
            matches = list(re.finditer(r"(?m)^(?: *)(?:pub(?:\(\w+\))? )?fn " + method + r"\(", text))
            assert len(matches) == 1, (file, method)
            match, = matches
            if meter:
                start = text.index("{", match.end()) + 1
                code = f"\n    let _phase = crate::Phase::enter({GROUPS.index(group)+1}, {list(METHODS).index(method)});"
                text = text[:start] + code + text[start:]
            elif not text[:match.start()].rstrip().endswith("#[inline(never)]"):
                text = text[:match.start()] + "#[inline(never)]\n" + text[match.start():]
        path.write_text(text)
    if meter:
        install_meter(dest)
    (dest / "framework.rs").touch()


def install_meter(dest):
    for anchor, extra in [
            ("unsafe fn alloc(&self, layout: Layout) -> *mut u8 {",
             "crate::traffic(0, 1); crate::traffic(1, layout.size());"),
            ("unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, new_size: usize) -> *mut u8 {",
             "crate::traffic(2, 1);"),
            ("let new_ptr = self.alloc(new_layout);", "crate::traffic(3, layout.size().min(new_size));")]:
        replace(dest, "arena.rs", anchor, anchor + "\n" + extra)
    replace(dest, "eval/expr.rs", "Expr::Func(f) => {",
            "Expr::Func(f) => { crate::call_kind(usize::from(f.module.is_some()));")
    replace(dest, "framework.rs", "let css = run();", "let css = run(); report_traffic();")
    with (dest / "framework.rs").open("a") as file:
        file.write(f"\nconst GROUPS:usize={len(GROUPS)+1}; const METHODS:usize={len(METHODS)};\n")
        file.write((ROOT / "audit/traffic.rs").read_text())


if __name__ == "__main__":
    generate(sys.argv[1], sys.argv[2] == "meter")
