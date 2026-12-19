"""Add timers to a separate observation build of experiment 14."""
from builtin_source import BUILD, ROOT, replace
import shutil

if __name__ == "__main__":
    dest = BUILD / "output-profile-src"
    shutil.copytree(BUILD / "function-src", dest, dirs_exist_ok=True)
    driver = "framework.rs"
    replace(dest, driver, 'eval::specialize::configure(&mode);', 'eval::specialize::configure("leaf");')
    replace(dest, driver, "let css = run();", """let t = std::time::Instant::now();
    let css = run();
    eprintln!("TIMES {} {:?}",t.elapsed().as_nanos(),TIMES.get());""")
    replace(dest, driver, "Ok(emit::emit(&out, options.style, options.charset))",
            "let _timer = Clock::start(6); Ok(emit::emit(&out, options.style, options.charset))")
    with (dest / driver).open("a") as file:
        file.write((ROOT / "output/profile.rs").read_text())
    flow = "eval/control_flow.rs"
    anchor = "// SITE so `@content` sees the includer's variables."
    replace(dest, flow, anchor, anchor + """
        crate::probe("mixin",&mixin.def.name,args.len());
        let arg_timer=crate::Clock::start(0);""")
    anchor = "let (evaled, arg_spans) = self.eval_call_args_spanned(args)?;\n        let content_block = content.map(|stmts| {"
    replace(dest, flow, anchor, anchor.replace("let content_block","drop(arg_timer); let setup=crate::Clock::start(1); let content_block"))
    anchor = "let r = self.exec(&mixin.def.body, parents, sink);"
    replace(dest, flow, anchor, "drop(setup); "+anchor)
    anchor = "self.leave_callable(saved_env);\n        result\n    }\n\n    /// `@include meta.apply"
    replace(dest, flow, anchor, "let _exit=crate::Clock::start(1); "+anchor)
    ev = "eval/mod.rs"
    anchor = "let (sel_str, interp_bounds) = self.eval_template_bounds(&rule.selector)?;"
    replace(dest, ev, anchor, "let selectors=crate::Clock::start(2); "+anchor)
    anchor = "let prev_selector = self.current_selector.replace(Rc::clone(&current));"
    replace(dest, ev, anchor, 'drop(selectors); crate::probe("rules","count",0); '+anchor)
    for method in ("eval_decl", "eval_custom_decl"):
        path = dest / ev
        s = path.read_text()
        pos = s.index("{",s.index("fn "+method+"("))+1
        path.write_text(s[:pos]+f'crate::probe("decl","{method}",0); let _timer=crate::Clock::start(3);'+s[pos:])
    anchor = "let vstr = self.declared_css(&value);"
    path.write_text(path.read_text().replace(anchor, "let css=crate::Clock::start(4); "+anchor+" drop(css);"))
    anchor = "self.apply_extends(out)?;"
    replace(dest, ev, anchor, "let ext=crate::Clock::start(5); "+anchor+" drop(ext);")
