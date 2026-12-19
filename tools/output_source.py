"""Patch an isolated compiler copy with three independently switched paths."""
import shutil
from builtin_source import BUILD, ROOT, replace

if __name__ == "__main__":
    dest = BUILD / "output-src"
    shutil.copytree(BUILD / "function-src", dest, dirs_exist_ok=True)
    shutil.copyfile(ROOT / "output/path.rs", dest / "eval/output.rs")
    ev, flow = "eval/mod.rs", "eval/control_flow.rs"
    replace(dest, ev, "mod templates;", "mod templates;\npub(crate) mod output;")
    replace(dest, ev, "template: templates::Slot,", "template: templates::Slot,\n    output: output::Slot,")
    replace(dest, "eval/scope.rs", "template: Default::default(),",
            "template: Default::default(),\n            output: Default::default(),")
    for method in ("lookup", "interpolates"):
        replace(dest, "eval/templates.rs", f"fn {method}(", f"pub(super) fn {method}(")
    anchor = "// SITE so `@content` sees the includer's variables.\n        let (evaled, arg_spans) = self.eval_call_args_spanned(args)?;"
    replace(dest, flow, anchor, anchor + """
        if content.is_none() && super::output::include(self,mixin,&evaled,sink).is_some() {
            let mut buffer=evaled.0;
            if buffer.capacity() <= REUSABLE_POSITIONAL_ARGS
                && self.positional_bufs.0.capacity() < buffer.capacity() {
                buffer.clear();
                self.positional_bufs = (buffer, arg_spans.positional);
            }
            return Ok(());
        }""")
    sel = "selector/mod.rs"
    replace(dest, sel, "pub(crate) struct ExtendPlan {",
            "pub(crate) struct ExtendPlan {\n    output_targets: Option<Targets>,")
    replace(dest, sel, "    ExtendPlan {\n        batches,",
            "    ExtendPlan {\n        output_targets: Targets::build(extensions),\n        batches,")
    with (dest / sel).open("a") as f:
        f.write((ROOT / "output/selector.rs").read_text())
    anchor = "    // Parse the rule's selectors into the typed model exactly once."
    replace(dest, ev, anchor, """    if let RuleSelectors::Raw(list)=selectors {
        output::count(5);
        if breaks.is_empty() && list.len()==1 && plan.unrelated(&list[0]) {
            output::count(0);
            return SelectorRewrite::Unchanged;
        }
    }
""" + anchor)
    replace(dest, ev, "pub(crate) enum OutItem {",
            "pub(crate) enum OutItem {\n    Run(String, SrcLines),")
    for anchor in ("Sink::AtRoot { body, .. } => match item {", ".map(|it| match it {"):
        replace(dest, ev, anchor, anchor + '\n                OutItem::Run(..) => unreachable!("runs only originate inside style rules"),')
    replace(dest, ev, "self.eval_decl(property, value,", "self.eval_decl(sink, property, value,")
    anchor = "    fn eval_decl(\n        &mut self,\n"
    replace(dest, ev, anchor, anchor + "        sink: &mut Sink<'_>,\n")
    anchor = "let vstr = self.declared_css(&value);\n        // A value that serializes"
    replace(dest, ev, anchor, """if output::enabled(4) && sink.is_rule() && !self.options.source_map {
            let lines=self.stamp(SrcLines{start:pos.line,end:end_line,start_col:pos.col.saturating_sub(1),..Default::default()});
            if output::write(sink,&prop,&value,important,lines,self.compressed()) {
                self.last_child_invisible=false;
                return Ok(None);
            }
        }
        """ + anchor)
    anchor = "match item {\n        OutItem::Decl {"
    text = (dest / "emit.rs").read_text()
    assert text.count(anchor) == 2
    first, middle, end = text.split(anchor)
    (dest / "emit.rs").write_text(first + """match item {
        OutItem::Run(text,lines) => {
            for line in text.split('\\n') {
                out.push_str(indent);
                out.push_str(line);
                out.push_str(";\\n");
            }
            *prev=*lines;
        }
        OutItem::Decl {""" + middle + """match item {
        OutItem::Run(text,_) => { out.push_str(text); true }
        OutItem::Decl {""" + end)
    replace(dest, "framework.rs", "eval::specialize::configure(&mode);",
            'eval::specialize::configure("leaf"); eval::output::configure(&mode);')
    replace(dest, "framework.rs", "eval::registers::report(); report();",
            "eval::registers::report(); report(); eval::output::report();")
