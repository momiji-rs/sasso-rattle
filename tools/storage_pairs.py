"""Group sibling operands into one owning array, preserving evaluation order."""
import re


def pairs(dest):
    def sub(file, pattern, replacement, count):
        path = dest / file
        s, actual = re.subn(pattern, replacement, path.read_text())
        assert actual == count, (file, pattern, actual)
        path.write_text(s)

    sub("ast.rs", r"lhs: Box<Expr>,\s+rhs: Box<Expr>,", "operands: Box<[Expr; 2]>,", 2)
    sub("parser/value.rs", r"lhs: Box::new\((.*)\),\s+rhs: Box::new\(rhs\),",
        r"operands: Box::new([\1, rhs]),", 10)
    sub("parser/at_rules.rs", r"lhs: Box::new\((.*)\),\s+rhs: Box::new\(rhs\),",
        r"operands: Box::new([\1, rhs]),", 2)
    file = "eval/specialize.rs"
    sub(file, r"op: BinOp::And,\s+lhs,", "op: BinOp::And, operands: outer,", 1)
    sub(file, r"op: BinOp::Neq,\s+lhs,\s+rhs,", "op: BinOp::Neq, operands: inner,", 1)
    sub(file, r"} = lhs.as_ref\(\)", "} = &outer[0]", 1)
    sub(file, r"\[lhs, rhs\].iter\(\).all", "inner.iter().all", 1)
    sub(file, r"matches!\(expr.as_ref\(\), Expr::Var", "matches!(expr, Expr::Var", 1)
    for file, arms in (("ast_writer.rs", 3), ("eval/specialize.rs", 1), ("eval/registers.rs", 1),
                       ("eval/calc.rs", 2), ("eval/memo.rs", 1), ("eval/mod.rs", 5), ("eval/expr.rs", 2)):
        path = dest / file
        def arm(match):
            pattern, body = match.groups()
            if body != "{":
                body = "{ " + body[:-1] + " }"
            return pattern.replace("lhs, rhs,", "operands,") + " => { let [lhs, rhs] = operands.as_ref();" + body[1:]
        pattern = r"(Expr::(?:Binary|Div) \{[^}]*?lhs, rhs,[^}]*?\}(?: \| Expr::Div \{[^}]*\})?) => (\{|[^\n]+,)"
        sub(file, pattern, arm, arms)
