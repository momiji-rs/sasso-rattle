// Local variables get dense slots in insertion order. A hint belongs to a
// variable read site, not to the environment it happened to see last time.
use super::*;
use std::cell::Cell;

const LIMIT: usize = 8;
pub(super) type Hint = Cell<u8>;
pub(crate) enum Frame {
    Local(Vec<(String, Value)>),
    Table(HashMap<String, Value>),
}

impl Frame {
    pub(super) fn global(&self) -> &HashMap<String, Value> {
        match self {
            Self::Table(map) => map,
            Self::Local(_) => unreachable!("module frame must be a table"),
        }
    }

    pub(super) fn global_mut(&mut self) -> &mut HashMap<String, Value> {
        match self {
            Self::Table(map) => map,
            Self::Local(_) => unreachable!("module frame must be a table"),
        }
    }

    pub(super) fn iter(&self) -> Box<dyn Iterator<Item = (&String, &Value)> + '_> {
        match self {
            Self::Table(map) => Box::new(map.iter()),
            Self::Local(v) => Box::new(v.iter().map(|(k, val)| (k, val))),
        }
    }

    pub(super) fn get(&self, name: &str) -> Option<&Value> {
        match self {
            Self::Table(map) => map.get(name),
            Self::Local(v) => v.iter().find(|p| p.0 == name).map(|p| &p.1),
        }
    }

    pub(super) fn contains_key(&self, name: &str) -> bool {
        self.get(name).is_some()
    }

    pub(super) fn get_mut(&mut self, name: &str) -> Option<&mut Value> {
        match self {
            Self::Table(map) => map.get_mut(name),
            Self::Local(v) => v.iter_mut().find(|p| p.0 == name).map(|p| &mut p.1),
        }
    }

    pub(super) fn bind(&mut self, name: &str, val: Value) {
        if let Some(old) = self.get_mut(name) {
            *old = val;
        } else {
            self.insert(name.to_owned(), val);
        }
    }

    pub(super) fn insert(&mut self, name: String, val: Value) {
        match self {
            Self::Local(v) => {
                if let Some(pair) = v.iter_mut().find(|p| p.0 == name) {
                    pair.1 = val;
                } else if v.len() < LIMIT {
                    v.push((name, val));
                } else {
                    let mut map: HashMap<_, _> = std::mem::take(v).into_iter().collect();
                    map.insert(name, val);
                    *self = Self::Table(map);
                }
            }
            Self::Table(map) => {
                map.insert(name, val);
            }
        }
    }
}

pub(super) fn local() -> Scope {
    Rc::new(RefCell::new(Frame::Local(Vec::new())))
}

pub(super) fn recycle(pool: &mut Vec<Scope>, mut scope: Scope) {
    if pool.len() < SCOPE_POOL_MAX {
        if let Some(frame) = Rc::get_mut(&mut scope) {
            if let Frame::Local(v) = frame.get_mut() {
                v.clear();
                pool.push(scope);
            }
        }
    }
}

impl Evaluator<'_> {
    #[inline]
    pub(super) fn lookup_hint(&self, name: &str, hint: &Hint) -> Option<Value> {
        #[cfg(vm_counts)]
        crate::bump(0);
        for scope in self.scopes.iter().rev() {
            let frame = scope.borrow();
            match &*frame {
                Frame::Local(v) => {
                    if let Some((key, val)) = v.get(hint.get() as usize) {
                        if key == name {
                            #[cfg(vm_counts)]
                            crate::bump(1);
                            return Some(val.clone());
                        }
                    }
                    if let Some(i) = v.iter().position(|p| p.0 == name) {
                        hint.set(i as u8);
                        #[cfg(vm_counts)]
                        crate::bump(2);
                        return Some(v[i].1.clone());
                    }
                }
                Frame::Table(map) => {
                    if let Some(val) = map.get(name) {
                        return Some(val.clone());
                    }
                }
            }
        }
        None
    }
}
