// State is owned by one evaluator or one eligible function within it.
// A rotating palette can evict entries without changing Sass semantics.
use super::*;
use crate::value::{Color, ColorSpace};
use std::cell::{Cell, OnceCell};

thread_local! {
    static MODE: Cell<u8> = const { Cell::new(0) };
}

pub(crate) fn configure(mode: &str) {
    MODE.set(match mode.trim_end_matches("-c") {
        "off" => 0,
        "hsl" => 1,
        "channels" => 2,
        "all" => 3,
        _ => panic!("unknown shade mode"),
    });
}

// Off and ineligible workloads never allocate the tables.
type Table<K, V> = OnceCell<Box<RefCell<HashMap<K, V>>>>;
type Hsl = (u64, u64, u64, bool);
type Channel = (usize, u8, usize);
type CachedNumber = (Rc<Color>, Number);
pub(super) type Results = Table<usize, CachedNumber>;

#[derive(Default)]
pub(super) struct Shades {
    colors: Table<Hsl, Rc<Color>>,
    channels: Table<Channel, CachedNumber>,
    #[cfg(shades_counts)]
    seen: RefCell<crate::fxhash::FxHashSet<(Rc<str>, u32, u32, Hsl)>>,
}

fn put<K: Eq + std::hash::Hash, V>(table: &Table<K, V>, key: K, value: V) {
    let mut entries = table.get_or_init(Default::default).borrow_mut();
    if entries.len() == 64 {
        entries.clear();
    }
    entries.insert(key, value);
}

// Every address key holds a strong reference for its entire lifetime.
// Rotate alignment bits away from the low end before hashing.
fn identity(c: &Rc<Color>) -> usize {
    (Rc::as_ptr(c) as usize).rotate_right(3)
}

impl Evaluator<'_> {
    // Called only after the numeric HSL intrinsic's normal guards. Preserve
    // the original f64 bits, including out-of-range values and signed zeros.
    pub(super) fn shade(
        &self,
        args: &[Value],
        pos: Pos,
        h: &Number,
        s: &Number,
        l: &Number,
    ) -> Option<Value> {
        let build = || crate::builtins::numeric_hsl(args, pos).ok();
        let key = (
            h.value.to_bits(),
            s.value.to_bits(),
            l.value.to_bits(),
            h.unit() == "deg",
        );
        #[cfg(shades_counts)]
        let site = {
            let site = format!(
                "{}-{}-{}",
                self.current_url
                    .rsplit('/')
                    .next()
                    .unwrap_or_default()
                    .replace(char::is_whitespace, "_"),
                pos.line,
                pos.col
            );
            crate::probe("total", &site, 0);
            if self.shades.seen.borrow_mut().insert((
                self.current_url.clone(),
                pos.line,
                pos.col,
                key,
            )) {
                crate::probe("unique", &site, 0);
            }
            site
        };
        if MODE.get() == 0 {
            return build();
        }
        let table = &self.shades.colors;
        if let Some(c) = table.get().and_then(|t| t.borrow().get(&key).cloned()) {
            #[cfg(shades_counts)]
            crate::probe("hit", &site, 0);
            return Some(Value::Color(c));
        }
        let value = build()?;
        if let Value::Color(c) = &value {
            put(table, key, c.clone());
        }
        Some(value)
    }

    // The existing per-site single-entry cache stays in front of this table.
    pub(super) fn shade_channel(
        &self,
        c: &Rc<Color>,
        space: ColorSpace,
        index: usize,
        compute: impl FnOnce() -> Number,
    ) -> Number {
        if MODE.get() < 2 {
            return compute();
        }
        let table = &self.shades.channels;
        let key = (identity(c), space as u8, index);
        if let Some(n) = table
            .get()
            .and_then(|t| t.borrow().get(&key).map(|(_, n)| n.clone()))
        {
            #[cfg(shades_counts)]
            crate::probe("channel", "hit", 0);
            return n;
        }
        #[cfg(shades_counts)]
        crate::probe("channel", "miss", 0);
        let n = compute();
        put(table, key, (c.clone(), n.clone()));
        n
    }

    // Read a single bare variable before assembling the generic arg vector.
    // The original memoizer is the only authority for storing a result.
    pub(super) fn shade_result(&self, f: &UserCallable, args: &[CallArg]) -> Option<Value> {
        if MODE.get() != 3 {
            return None;
        }
        let cache = f.memo.get()?.as_deref()?;
        let [arg] = args else { return None };
        let Expr::Var { name, hint, .. } = &arg.value else {
            return None;
        };
        if arg.name.is_some()
            || arg.splat
            || self.options.source_map
            || self.in_plain_css
            || self.in_supports_declaration
            || !self.options.functions.is_empty()
        {
            return None;
        }
        let Value::Color(c) = self.read_site(name, hint, Value::clone)? else {
            return None;
        };
        cache.current(f)?;
        let key = identity(&c);
        if let Some(n) = cache
            .shades
            .get()
            .and_then(|t| t.borrow().get(&key).map(|(_, n)| n.clone()))
        {
            #[cfg(shades_counts)]
            crate::probe("shortcut", &f.def.name, 0);
            return Some(Value::Number(n));
        }
        let value = cache.get(&memo::Key::from(c.as_ref()))?;
        if let Value::Number(n) = &value {
            #[cfg(shades_counts)]
            crate::probe("seed", &f.def.name, 0);
            put(&cache.shades, key, (c, n.clone()));
        }
        Some(value)
    }
}
