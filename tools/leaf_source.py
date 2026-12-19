"""Pass root classes and completed single blocks directly to their consumers."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "leaf-src"
shutil.copytree(BUILD / "utility-src", dest, dirs_exist_ok=True)
shutil.copyfile(ROOT / "leaf/direct.rs", dest / "eval/leaf.rs")
mod = "eval/mod.rs"
replace(dest, mod, "mod utility;", "mod utility; mod leaf;")
path = dest / mod
s = path.read_text()
a = s.index("        let (sel_str, interp_bounds) = self.eval_template_bounds(&rule.selector)?;")
b = s.index("        // Drop \"bogus combinator\"", a)
before, middle = s[a:b].split("\n", 1)
# Retain the original selector text for deferred errors on the general path.
s = s[:a] + before.replace("let (sel_str", "let (mut sel_str") + r"""
        #[cfg(leaf_counts)]
        crate::probe("rule", "all", 0);
        let (current, full_lbs, maybe_bogus, any_percent) =
            if parents.is_empty() && !self.in_keyframes && leaf::class(sel_str.trim_end_matches([' ', '\t'])) {
                #[cfg(leaf_counts)]
                crate::probe("rule", "class", 0);
                let mut name = std::mem::take(&mut sel_str).into_owned();
                name.truncate(name.trim_end_matches([' ', '\t']).len());
                (vec![name], Vec::new(), false, false)
            } else {
""" + middle + """                (current, full_lbs, maybe_bogus, any_percent)
            };
""" + s[b:]
path.write_text(s)
replace(dest, mod, "        let mut flushed: Option<usize> = None;\n        let at_depth",
        "        let mut direct = false;\n        let mut flushed: Option<usize> = None;\n        let at_depth")
replace(dest, mod, "            if r.is_ok() && child.flush_rule_block() {",
        """            if cfg!(leaf_block) && r.is_ok() && matches!(&child, Sink::Rule {
                selectors, items, nested, flushed, ..
            } if !selectors.is_empty() && !items.is_empty() && nested.is_empty() && flushed.is_none()) {
                direct = true;
                self.last_child_invisible = false;
            } else if r.is_ok() && child.flush_rule_block() {""")
anchor = "        if flushed.is_none() && !self.in_keyframes {"
replace(dest, mod, anchor, """        if direct {
            sink.emit_leaf(OutNode::Rule {
                selectors: RuleSelectors::Raw(emitted),
                linebreaks: opt_linebreaks_slice(&emit_linebreaks),
                items, lines: rule_lines, extend_base,
            }, !self.last_child_invisible);
            self.last_child_invisible = false;
            return Ok(());
        }
""" + anchor)
expr = "eval/expr.rs"
s = (dest / expr).read_text()
a = s.index("                    let v = self.eval_expr(e)?;", s.index("fn eval_template_bounds"))
b = s.index("                    let len = s[at..].chars().count();", a)
s = s[:a] + """                    let at = s.len();
                    if !cfg!(leaf_join) || !super::leaf::join(self, e, &mut s) {
                        let v = self.eval_expr(e)?;
                        interp_checked_into(&mut s, &v)?;
                    }
""" + s[b:]
(dest / expr).write_text(s)
(dest / "framework.rs").touch()
