"""Add bounded HSL and color result tables to the experiment 30 evaluator."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "shades-src"
shutil.copytree(BUILD / "pathmemo-src", dest, dirs_exist_ok=True)
shutil.copy(ROOT / "shades/cache.rs", dest / "eval/shades.rs")
replace(dest, "framework.rs", "eval::pathmemo::configure(&mode);",
        'eval::pathmemo::configure("bounded"); eval::shades::configure(&mode);')
for anchor, extra in (("mod memo;", "pub(crate) mod shades;"),
                      ("recording_path: bool,", "shades: shades::Shades,"),
                      ("recording_path: false,", "shades: Default::default(),")):
    replace(dest, "eval/mod.rs", anchor, anchor + "\n    " + extra)

for old, new in (
    ("fn hsl(args:", "fn hsl(ev: &Evaluator<'_>, args:"),
    ("crate::builtins::numeric_hsl(args, pos).ok()", "ev.shade(args, pos, h, s, l)"),
    ("hsl(args, pos)?", "hsl(self, args, pos)?"),
    ("hsl(&values, call.pos)?", "hsl(self, &values, call.pos)?"),
):
    replace(dest, "eval/intrinsic.rs", old, new)

replace(dest, "eval/recipe.rs", "let number = cache.read(c, || {",
        "let number = cache.read(c, || self.shade_channel(c, *space, *index, || {")
replace(dest, "eval/recipe.rs", "});\n            Some((*space, *index, number.value))",
        "}));\n            Some((*space, *index, number.value))")

# Both lookup paths check the same live lexical dependencies.
for old, new in (
    ("pub(super) struct Cache {", "pub(super) struct Cache {\n    pub(super) shades: shades::Results,"),
    ("values: RefCell::default(),", "values: RefCell::default(), shades: Default::default(),"),
    ("    // Lexical function frames are live.", """    cache.current(f)?;
    #[cfg(call_counts)]
    crate::probe("eligible", &f.def.name, 1);
    Some((cache, Key::from(color.as_ref())))
}

impl Cache {
    pub(super) fn current(&self, f: &UserCallable) -> Option<()> {
    // Lexical function frames are live."""),
    ("in &cache.dependencies {", "in &self.dependencies {"),
    ("""    #[cfg(call_counts)]
    crate::probe("eligible", &f.def.name, 1);
    Some((cache, Key::from(color.as_ref())))
}

impl Cache {
    pub(super) fn get""", """    Some(())
    }

    pub(super) fn get"""),
):
    replace(dest, "eval/memo.rs", old, new)
anchor = "if let Some(v) = super::specialize::leaf(self, func, args) {"
replace(dest, "eval/control_flow.rs", anchor,
        "if let Some(v) = self.shade_result(func, args) { return Ok(v); }\n        " + anchor)
