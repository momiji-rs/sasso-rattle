// Extend experiment 07's checked function language with one to three
// positional scalar inputs. No stringify-and-compare or fuzzy equality.
#[derive(Hash, PartialEq, Eq)]
enum Scalar {
    Number(u64, String),
    Text(Rc<str>, bool),
    Bool(bool),
    Null,
    Color(Box<ColorKey>),
}

impl Scalar {
    fn take(value: &Value) -> Option<Self> {
        Some(match value {
            Value::Number(n) if !n.has_complex_units() => {
                Self::Number(n.value.to_bits(), n.unit().to_owned())
            }
            Value::Str(s) => Self::Text(s.text.clone(), s.quoted),
            Value::Bool(b) => Self::Bool(*b),
            Value::Null => Self::Null,
            Value::Color(c) => Self::Color(Box::new(c.into())),
            _ => return None,
        })
    }
}

pub(super) struct Key(Vec<Scalar>);

pub(super) fn prepare<'a>(f: &'a UserCallable, args: &EvaledArgs) -> Option<(&'a Cache, Key)> {
    let n = args.0.len();
    if !(1..=3).contains(&n) || !args.1.is_empty() || f.def.params.params.len() != n {
        return None;
    }
    let cache = f
        .memo
        .get_or_init(|| {
            let check = Check::body(f, true)?;
            Some(Box::new(Cache {
                dependencies: check.dependencies,
                values: RefCell::default(),
            }))
        })
        .as_deref()?;
    for (name, original) in &cache.dependencies {
        if !Rc::ptr_eq(&lookup(f, name)?, &original.upgrade()?) {
            return None;
        }
    }
    let key = args
        .0
        .iter()
        .map(Scalar::take)
        .collect::<Option<Vec<_>>>()?;
    #[cfg(call_counts)]
    crate::probe("eligible", &f.def.name, n);
    Some((cache, Key(key)))
}

impl Cache {
    pub(super) fn get(&self, key: &Key) -> Option<Value> {
        self.values.borrow().get(&key.0).cloned()
    }

    pub(super) fn store(&self, key: Key, value: &Value) {
        if matches!(
            value,
            Value::Number(_) | Value::Str(_) | Value::Bool(_) | Value::Null | Value::Color(_)
        ) {
            let mut values = self.values.borrow_mut();
            if values.len() < 256 {
                values.insert(key.0, value.clone());
            }
        }
    }
}
