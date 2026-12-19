"""Count selector decisions in an untimed experiment 26 observer."""
from argparse import ArgumentParser
import shutil

from builtin_source import replace
from dimensions_bench import probes
from hotspots import BUILD, CASES, VERSIONS, inputs, run, save

BINARY = BUILD / "hotspots-selectors"


def instrument():
    dest = BUILD / "hotspots-selectors-src"
    shutil.copytree(BUILD / "dimensions-src", dest, dirs_exist_ok=True)

    def prefix(anchor, label):
        replace(dest, "eval/mod.rs", anchor, f'crate::probe("rule","{label}",0);\n' + anchor)

    prefix("let has_placeholder = || match selectors {", "visited")
    prefix("let joined = v.join(\", \");", "parse")
    prefix("let result = crate::selector::extend_selectors(parsed, breaks, plan, scope, extend_base);",
           "extend")
    prefix("let strings = selectors.to_strings();", "media_check")
    prefix("let candidate = Candidate {\n                        context,", "media_parse")
    prefix("if !self\n                        .groups\n                        .iter()", "media_visit")
    for anchor, label in (
        ("if plan.is_empty() && !has_placeholder() {", "empty"),
        ("if breaks.is_empty() && list.len()==1 && plan.unrelated(&list[0]) {", "unrelated"),
        ("if let Some(hit)=key.as_ref().and_then(|k|plan.cached(k)) {", "cached"),
        ("if result.all_placeholders {", "drop"),
    ):
        replace(dest, "eval/mod.rs", anchor, anchor + f' crate::probe("rule","{label}",0);')
    anchor = "if plan.independent_rule(&p) {"
    replace(dest, "eval/mod.rs", anchor, anchor + """
        crate::probe("rule","independent",0);
        // Extending is unnecessary here, but typed rendering can still change
        // the output. Compare every rendered selector with its own raw entry.
        let same = p.len() == v.len() && p.iter().zip(v.iter()).all(|(one, raw)| one.render() == *raw);
        let shape = if !breaks.is_empty() { "breaks" } else if v.len() == 1 { "one" } else { "many" };
        crate::probe(if same { "identical" } else { "normalized" },shape,0);
        if v.len() > 1 && v.iter().all(|raw| plan.unrelated(raw)) {
            crate::probe("list", if same { "identical" } else { "normalized" },0);
        }
    """)
    (dest / "framework.rs").touch()


def check():
    paths, rows = inputs(), {}
    for name in CASES:
        path = paths[name]
        rows[name] = {}
        for suffix, style in (("", "expanded"), ("-c", "compressed")):
            mode = "all" + suffix
            css, _ = run(VERSIONS["after"][0], path, mode)
            data = probes(path, BINARY, mode, css)
            rows[name][style] = {k.removesuffix("/0"): n for k, n in data.items()}
        print(name, rows[name]["expanded"], flush=True)
    save("selectors", rows)


if __name__ == "__main__":
    args = ArgumentParser(description=__doc__)
    args.add_argument("--instrument", action="store_true")
    if args.parse_args().instrument:
        instrument()
    else:
        check()
