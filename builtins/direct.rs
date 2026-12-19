// Called after namespace resolution, argument evaluation and deprecations.
// Only handle complete, valid signatures. A miss reuses the same values.
use super::*;

#[inline]
pub(super) fn direct(
    module: &str,
    member: &str,
    args: &[Value],
    named: &[(String, Value)],
    pos: Pos,
) -> Option<Value> {
    let result = match (module, member, args, named) {
        ("math", "div", [Value::Number(a), Value::Number(b)], []) => Value::Number(a.div(b)),
        ("meta", "type-of", [arg], []) => Value::Str(SassStr {
            text: arg.type_name().into(),
            quoted: false,
        }),
        ("map", "get", [Value::Map(map), key], []) => {
            map.get(key).cloned().unwrap_or(Value::Null).without_slash()
        }
        ("map", "has-key", [Value::Map(map), key], []) => Value::Bool(map.get(key).is_some()),
        ("map", "merge", [Value::Map(a), Value::Map(b)], []) => {
            Value::Map(crate::builtins::shallow_merge(a.clone(), b))
        }
        ("color", "channel", [Value::Color(c), Value::Str(name)], [(key, space)])
            if key == "space" && name.quoted =>
        {
            use crate::builtins::{channel_number, convert_modern, legacy_to_modern, space_arg};
            let space = space_arg(space, pos).ok()?;
            let i = space
                .channel_names()
                .iter()
                .position(|s| *s == name.text.as_ref())?;
            let mc = convert_modern(&legacy_to_modern(c), space);
            Value::Number(channel_number(space, i, mc.channels[i].unwrap_or(0.0)))
        }
        _ => return None,
    };
    #[cfg(call_counts)]
    crate::probe(module, member, args.len() + named.len());
    Some(result)
}
