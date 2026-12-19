"""Apply isolated patches to experiment 07's hybrid compiler in build/."""
import shutil
import sys

from builtin_source import BUILD, ROOT, counters, replace


def install(dest):
    shutil.copyfile(ROOT / "templates/plan.rs", dest / "eval/templates.rs")
    replace(dest, "eval/mod.rs", "mod memo;", "mod memo;\nmod templates;")
    replace(dest, "eval/mod.rs", "memo: memo::Memo,", "memo: memo::Memo,\n    template: templates::Slot,")
    replace(dest, "eval/scope.rs", "memo: Default::default(),",
            "memo: Default::default(),\n            template: Default::default(),")
    anchor = "let (evaled, arg_spans) = self.eval_call_args_spanned(args)?;"
    replace(dest, "eval/control_flow.rs", anchor + "\n        let memo =", anchor + """
        if !self.options.source_map && !self.in_plain_css && !self.in_supports_declaration
            && self.options.functions.is_empty() && evaled.1.is_empty()
        {
            if let Some(result) = super::templates::render(func, &evaled.0) {
                let mut buffer = evaled.0;
                if buffer.capacity() <= REUSABLE_POSITIONAL_ARGS
                    && self.positional_bufs.0.capacity() < buffer.capacity()
                {
                    buffer.clear();
                    self.positional_bufs = (buffer, arg_spans.positional);
                }
                return Ok(result);
            }
        }
        let memo =""")


if __name__ == "__main__":
    name = sys.argv[1]
    assert name in ("inline", "plan", "combined")
    dest = BUILD / f"template-{name}-src"
    shutil.copytree(BUILD / "builtin-hybrid-src", dest, dirs_exist_ok=True)
    if name in ("inline", "combined"):
        anchor = "pub(crate) fn without_slash(self) -> Value {"
        replace(dest, "value.rs", anchor, "#[inline(always)]\n    " + anchor)
    if name in ("plan", "combined"):
        install(dest)
    counters(dest, "counts.rs")
    (dest / "framework.rs").write_text((dest / "lib.rs").read_text() + (ROOT / "runtime/framework.rs").read_text())
