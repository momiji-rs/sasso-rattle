"""Test whether an entire @each suffix has a stable, false condition."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "tailguard-src"
shutil.copytree(BUILD / "scan-src", dest, dirs_exist_ok=True)
shutil.copy(ROOT / "tailguard/plan.rs", dest / "eval/tailguard.rs")
replace(dest, "framework.rs", "eval::scan::configure(&mode);", "eval::tailguard::configure(&mode);")
replace(dest, "eval/mod.rs", "pub(crate) use contrast::scan;",
        "pub(crate) use contrast::scan; pub(crate) mod tailguard;")
replace(dest, "eval/mod.rs", """                        result = p.scan(self, &e.vars, &items, parents, sink, &mut start);
                    }""", """                        result = p.scan(self, &e.vars, &items, parents, sink, &mut start);
                    } else if e.body.len() == 1 && n >= 2 {
                        if let Some(guard) = tailguard::Guard::prepare(self, e, n) {
                            match guard.prefix(self, e, &items, span, parents, sink) {
                                Ok(next) => start = next,
                                Err(error) => result = Err(error),
                            }
                        }
                    }""")
