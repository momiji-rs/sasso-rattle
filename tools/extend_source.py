"""Install the extension experiment in a copy of experiment 15's compiler."""
import shutil
from builtin_source import BUILD, ROOT, replace

dest = BUILD / "extend-src"
sel = "selector/mod.rs"
ev = "eval/mod.rs"


def patch(name, old, new):
    replace(dest, name, old, new)


def index():
    with (dest / sel).open("a") as file:
        file.write((ROOT / "extend/index.rs").read_text())
    anchor = "    output_targets: Option<Targets>,"
    patch(sel, anchor, anchor + """
    reverse: Option<BatchIndex>,
    dependencies: Option<FxHashSet<Simple>>,
    memo: Memo,
    foreign_store: OnceCell<Vec<Extension>>,""")
    anchor = "        output_targets: Targets::build(extensions),"
    patch(sel, anchor, anchor + """
        reverse: reverse_index(&batches),
        dependencies: (enabled(2) && !targets.is_empty()).then_some(targets),
        memo: Memo::default(),
        foreign_store: OnceCell::new(),""")
    anchor = "        {\n            for (bi, batch) in batches.iter().enumerate() {"
    patch(sel, anchor, """        if let Some(index)=&plan.reverse {
            current=scheduled(current,current_simples,plan,index,&pre_set,scope);
        } else {
            for (bi, batch) in batches.iter().enumerate() {""")
    anchor = "if registry_origins.iter().all(|o| ext.origin_closure.contains(o)) {"
    patch(sel, anchor, """if enabled(2) && !registry.is_empty() && independent(&ext.extenders,&all_targets) {
                    count(2,1);
                    std::borrow::Cow::Borrowed(&registry[..0])
                } else """ + anchor)
    # A local-only plan cannot contribute a foreign batch. Otherwise
    # enumerating the empty set still costs one scan per selector list.
    anchor = "let foreign: Vec<usize> = if plan.legacy_order {"
    patch(sel, anchor, "let foreign: Vec<usize> = if plan.legacy_order || (enabled(1) && single_module) {")
    anchor = "let mut foreign_entries: Vec<&Extension> ="
    patch(sel, anchor, """let build_store=|| {
                count(6,1);
                """ + anchor)
    anchor = "let foreign_store: Vec<Extension> = foreign_entries.into_iter().cloned().collect();"
    patch(sel, anchor, """foreign_entries.into_iter().cloned().collect::<Vec<_>>()
            };
            count(7,1);
            let owned;
            let foreign_store=if enabled(4) {
                plan.foreign_store.get_or_init(build_store)
            } else {
                owned=build_store();
                &owned
            };""")
    patch(sel, "                &foreign_store,", "                foreign_store,")


def sharing():
    anchor = "    // Parse the rule's selectors into the typed model exactly once."
    patch(ev, anchor, """    let key=match selectors {
        RuleSelectors::Raw(v)=>plan.memo_key(v,breaks,extend_base),
        _=>None,
    };
    if let Some(hit)=key.as_ref().and_then(|k|plan.cached(k)) {
        return match hit {
            None=>SelectorRewrite::Drop,
            Some((selectors,b))=>SelectorRewrite::Changed(RuleSelectors::Parsed(selectors),b),
        };
    }
""" + anchor)
    anchor = "                    parsed_owned = p;"
    patch(ev, anchor, """                    if plan.independent_rule(&p) {
                        // Retain the typed representation so canonical rendering
                        // still happens even if no rewriting is necessary.
                        let shared: Rc<[crate::selector::Complex]>=p.into();
                        if let Some(k)=key {plan.remember(k,Some((shared.clone(),breaks.to_vec())));}
                        return SelectorRewrite::Changed(RuleSelectors::Parsed(shared),breaks.to_vec());
                    }
""" + anchor)
    anchor = """    if result.all_placeholders {
        return SelectorRewrite::Drop;
    }
    SelectorRewrite::Changed(RuleSelectors::Parsed(result.selectors.into()), result.breaks)"""
    patch(ev, anchor, """    if result.all_placeholders {
        if let Some(k)=key {plan.remember(k,None);}
        return SelectorRewrite::Drop;
    }
    let shared: Rc<[crate::selector::Complex]>=result.selectors.into();
    if let Some(k)=key {plan.remember(k,Some((shared.clone(),result.breaks.clone())));}
    SelectorRewrite::Changed(RuleSelectors::Parsed(shared), result.breaks)""")


if __name__ == "__main__":
    shutil.copytree(BUILD / "output-src", dest, dirs_exist_ok=True)
    index()
    sharing()
    patch("framework.rs", "eval::output::configure(&mode);",
          'eval::output::configure("pair"); selector::configure(&mode);')
    patch("framework.rs", "eval::output::report();", "eval::output::report(); selector::report();")
