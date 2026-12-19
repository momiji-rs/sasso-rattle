"""Install AST-local literal collection caches without a global registry."""
from builtin_source import ROOT, replace


def freeze(dest):
    def patch(file, old, new):
        replace(dest, file, old, new)

    with (dest / "ast.rs").open("a") as f:
        f.write((ROOT / "storage/freeze.rs").read_text())
    patch("ast.rs", "items: Box<[Expr]>,", "items: Box<[Expr]>, cache: LiteralCache,")
    patch("ast.rs", "Map(Box<[(Expr, Expr)]>),", "Map(Box<[(Expr, Expr)]>, LiteralCache),")
    for file, count in (("parser/value.rs", 9), ("parser/at_rules.rs", 2)):
        path = dest / file
        s = path.read_text()
        assert s.count("Expr::List {") == count
        path.write_text(s.replace("Expr::List {", "Expr::List { cache: Default::default(),"))
    patch("parser/value.rs", "cache: Default::default(),\n                items,\n                sep,\n                bracketed: false,",
          "cache: _, items, sep, bracketed: false,")
    anchor = "Expr::Map(finish_scratch(&mut self.map_scratch, start))"
    patch("parser/value.rs", anchor, anchor[:-1] + ", Default::default())")
    for file, var in (("ast_writer.rs", "pairs"), ("eval/specialize.rs", "items"), ("eval/memo.rs", "items")):
        path = dest / file
        path.write_text(path.read_text().replace(f"Expr::Map({var})", f"Expr::Map({var}, _)"))
    for file in ("ast_writer.rs", "eval/calc.rs"):
        anchor = "Expr::List {\n" + (" " * (12 if file == "ast_writer.rs" else 16)) + "items,"
        patch(file, anchor, anchor + " cache: _,")
    file = "eval/expr.rs"
    patch(file, "Expr::List {\n                items,", "Expr::List { cache, items,")
    patch(file, "let mut vals = Vec::with_capacity(items.len());",
          "if let Some(v)=cache.read() { return Ok(v); } let mut vals = Vec::with_capacity(items.len());")
    patch(file, "Ok(Value::List(List {\n                    items: vals.into(),",
          "let result = Value::List(List {\n                    items: vals.into(),")
    patch(file, "}))\n            }\n            Expr::Map(entries) => {", """});
                cache.capture(&result,items.len(),items.iter());
                Ok(result)
            }
            Expr::Map(entries, cache) => {
                if let Some(v)=cache.read() { return Ok(v); }""")
    patch(file, "Ok(Value::Map(Map::new(resolved)))", """let result=Value::Map(Map::new(resolved));
                cache.capture(&result,entries.len(),entries.iter().flat_map(|(k,v)|[k,v]));
                Ok(result)""")
