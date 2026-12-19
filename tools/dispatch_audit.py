"""Count binary visits and successful fast paths outside the timing builds."""
import shutil
import sys
from builtin_source import BUILD, replace

name = sys.argv[1]
dest = BUILD / f"dispatch-{name}-audit-src"
shutil.copytree(BUILD / f"{name}-src", dest, dirs_exist_ok=True)
anchor = "Expr::Binary { op, lhs, rhs, pos" + (", plan" if name == "dispatch" else "") + " } => {"
event = '"all"'
if name == "dispatch":
    event = 'match plan { ' + ', '.join('crate::plan::Plan::' + kind + ' => "' + kind.lower() + '"'
                                       for kind in ("Numeric", "Leaf", "Type", "Product",
                                                    "Predicate", "Channel", "Ordinary")) + ' }'
replace(dest, "eval/expr.rs", anchor, anchor + '\ncrate::probe("binary", ' + event + ',0);')
if name == "dispatch":
    # Inspect values that the normal slow path already produced. Do not
    # perform extra variable lookups or second evaluations in the observer.
    anchor = "eval_binary(*op, l.without_slash(), r.without_slash(), *pos)"
    replace(dest, "eval/expr.rs", anchor, """
        if *plan == crate::plan::Plan::Numeric {
            let _pause = crate::arena::pause();
            fn kind(v: &Value) -> &str {
                match v {
                    Value::Number(n) if n.has_complex_units() => "complex",
                    Value::Number(n) if !n.is_unitless() => n.unit(),
                    Value::Slash(..) => "slash",
                    _ => v.type_name(),
                }
            }
            let operator = match op {
                BinOp::Add => "+", BinOp::Sub => "-", BinOp::Mul => "*", BinOp::Mod => "%",
                BinOp::Lt => "<", BinOp::Le => "<=", BinOp::Gt => ">", BinOp::Ge => ">=",
                _ => unreachable!(),
            };
            crate::probe("fallback",&format!("{}{}{}", kind(&l), operator, kind(&r)), 2);
        }
        """ + anchor)
