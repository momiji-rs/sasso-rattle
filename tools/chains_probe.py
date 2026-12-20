"""Count scope operations separately from elapsed and stack sampling runs."""
from builtin_source import BUILD, replace
from reads_phases import instrument

instrument("chains", "chains")
dest = BUILD / "chains-phase-src"
file = "eval/scope.rs"
anchor = "        let file = self.enter_origin_file(Some(&c.origin));"
replace(dest, file, anchor, anchor + """
        crate::probe("depth", "caller", self.scopes.len());
        crate::probe("depth", "captured", c.env.len());
        crate::probe("depth", "chains_free", self.chain_pool.len());
        crate::probe("entry", &c.def.name, usize::from(file.is_some()));
        let same = Rc::ptr_eq(&self.used_modules, &c.env_modules.used_modules)
            && Rc::ptr_eq(&self.star_modules, &c.env_modules.star_modules)
            && Rc::ptr_eq(&self.used_user_modules, &c.env_modules.used_user_modules)
            && Rc::ptr_eq(&self.star_user_modules, &c.env_modules.star_user_modules);
        crate::probe("modules", "same", usize::from(same));""")
anchor = "        let scope = self.scope_pool.pop().unwrap_or_else(slots::local);"
replace(dest, file, anchor, """        crate::probe("depth", "locals_free", self.scope_pool.len());
""" + anchor)
anchor = "            slots::recycle(&mut self.scope_pool, scope);"
replace(dest, file, anchor, """            let before = self.scope_pool.len();
""" + anchor + """
            crate::probe("pool", "recycled", usize::from(before < self.scope_pool.len()));""")
file = "eval/slots.rs"
replace(dest, file, 'if AUDIT.get() {\n        crate::probe("directory", event, depth);\n    }',
        'crate::probe("directory", event, depth);')
anchor = "pub(super) fn switch_chain() {"
replace(dest, file, anchor, anchor + '\n    crate::probe("transition", "invalidate", 0);')
replace(dest, file, "        GENERATION.set(previous);",
        '        crate::probe("transition", "restore", 0);\n        GENERATION.set(previous);')
(dest / "framework.rs").touch()
