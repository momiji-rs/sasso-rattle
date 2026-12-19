"""Use the experiment 27 meter, keeping extra selector counts off the heap."""
from audit_source import BUILD, ROOT, generate, replace

generate("lists", True)
dest = BUILD / "audit-lists-meter-src"
anchor = "fn probe(family: &str, name: &str, n: usize) {"
replace(dest, "framework.rs", anchor, anchor + '\n    if family=="lists" {return list_event(name);}')
replace(dest, "framework.rs", "report_traffic();", "report_traffic(); list_report();")
anchor = "compile(std::hint::black_box(&source), &options).unwrap()"
replace(dest, "framework.rs", anchor, """if std::env::var_os("LISTS_MAP").is_some() {
            let mapped = compile_with_source_map(&source, &options).unwrap();
            eprintln!("MAP {}", mapped.source_map.to_json());
            mapped.css
        } else {
            """ + anchor + """
        }""")
with (dest / "framework.rs").open("a") as f:
    f.write((ROOT / "lists/observer.rs").read_text())
