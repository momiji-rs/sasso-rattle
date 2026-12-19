"""Build each representation from the same experiment 16 driver."""
import shutil
import sys
from builtin_source import BUILD, ROOT, replace

variant = sys.argv[1]
dest = BUILD / f"storage-{variant}-src"
shutil.copytree(BUILD / "extend-direct-src", dest, dirs_exist_ok=True)


def patch(file, old, new):
    replace(dest, file, old, new)


def narrow():
    # Keep the canonical spelling behind a thin handle. Literal handles
    # are allocated once per distinct unit per parser, including unitless.
    patch("ast.rs", "Number(f64, Rc<str>),", "Number(f64, Rc<Rc<str>>),")
    patch("parser/mod.rs", "unit_names: Vec<Rc<str>>", "unit_names: Vec<Rc<Rc<str>>>")
    file = "parser/value.rs"
    patch(file, "unit_names: &mut Vec<Rc<str>>, unit: &str) -> Rc<str>",
          "unit_names: &mut Vec<Rc<Rc<str>>>, unit: &str) -> Rc<Rc<str>>")
    patch(file, "find(|u| u.as_ref() == unit)", "find(|u| u.as_ref().as_ref() == unit)")
    patch(file, "let interned: Rc<str> = Rc::from(unit);", "let interned = Rc::new(Rc::<str>::from(unit));")
    file = "value.rs"
    patch(file, "Single(Rc<str>),", "Single(Rc<Rc<str>>),")
    patch(file, "Units::Single(Rc::from(unit))", "Units::Single(Rc::new(Rc::from(unit)))")
    patch(file, "Some(u) => Units::Single(u),", "Some(u) => Units::Single(Rc::new(u)),")
    patch(file, "with_shared_unit(value: f64, unit: &Rc<str>)", "with_shared_unit(value: f64, unit: &Rc<Rc<str>>)")
    patch(file, "Units::Single(u) => std::slice::from_ref(u)", "Units::Single(u) => std::slice::from_ref(u.as_ref())")
    patch(file, "Complex(Box<ComplexUnits>)", "Complex(Rc<ComplexUnits>)")
    patch(file, "Units::Complex(Box::new(ComplexUnits", "Units::Complex(Rc::new(ComplexUnits")
    patch(file, "Slash(Box<Number>, String)", "Slash(Box<Number>, Rc<str>)")
    for file in ("value.rs", "eval/binop.rs"):
        path = dest / file
        s = path.read_text()
        assert s.count("Value::Slash(_, repr) => repr.clone()") == (2 if file == "value.rs" else 1)
        path.write_text(s.replace("Value::Slash(_, repr) => repr.clone()", "Value::Slash(_, repr) => repr.to_string()"))
    patch("builtins/color/legacy.rs", "Value::Slash(Box::new(a.div(b)), s.to_string())", "Value::Slash(Box::new(a.div(b)), s.into())")
    patch("eval/binop.rs", "Value::Slash(Box::new(a.div(&b)), repr)", "Value::Slash(Box::new(a.div(&b)), repr.into())")
    for file in ("value.rs", "eval/mod.rs"):
        patch(file, '"1/2".to_string()),', '"1/2".into()),')


if variant in ("pairs", "both", "combined"):
    from storage_pairs import pairs
    pairs(dest)
if variant in ("narrow", "both", "combined"):
    narrow()
if variant in ("freeze", "combined"):
    from storage_freeze import freeze
    freeze(dest)
(dest / "framework.rs").touch()
