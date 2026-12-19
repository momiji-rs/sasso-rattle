fn main() {
    use std::mem::size_of;
    use value::*;
    macro_rules! measure {
        ($($name:ty),+) => {
            $(println!("{} {}", stringify!($name), size_of::<$name>());)+
        }
    }
    measure!(
        Value,
        Number,
        Color,
        SassStr,
        List,
        Map,
        CalcNode,
        SassFunction,
        (String, Value),
        (Value, Value)
    );
}
