#[cfg(test)]
mod binding_reads {
    use super::*;

    #[test]
    fn slash_conversion_is_shallow_and_leaves_the_binding_intact() {
        let slash = Value::Slash(Box::new(Number::unitless(0.5)), "1/2".into());
        let list = Value::List(List {
            items: vec![slash.clone()].into(),
            sep: ListSep::Space,
            bracketed: false,
            keywords: None,
        });
        for value in [&slash, &list, &Value::Null, &Value::Bool(true)] {
            assert_eq!(value.read_binding(), value.clone().without_slash());
        }
        assert!(matches!(slash, Value::Slash(..)));
        assert!(matches!(slash.read_binding(), Value::Number(_)));
        assert_eq!(list.read_binding(), list);
    }
}
