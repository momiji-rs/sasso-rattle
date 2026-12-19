// Keep mutable builders in the parser and extension engine. Only the
// finished sequences use this read-only representation.
use super::{ComplexComponent, Simple};
use std::ops::Deref;

macro_rules! segment {
    ($name:ident, $item:ty, $storage:ty) => {
        #[derive(Default)]
        pub(crate) struct $name {
            data: $storage,
            #[cfg(segment_counts)]
            unread_copy: std::cell::Cell<bool>,
        }

        impl From<Vec<$item>> for $name {
            fn from(data: Vec<$item>) -> Self {
                #[cfg(segment_counts)]
                crate::probe(stringify!($name), "new", data.len());
                Self {
                    data: data.into(),
                    #[cfg(segment_counts)]
                    unread_copy: std::cell::Cell::new(false),
                }
            }
        }

        impl $name {
            pub(crate) fn as_slice(&self) -> &[$item] {
                #[cfg(segment_counts)]
                self.unread_copy.set(false);
                &self.data
            }
        }

        impl Clone for $name {
            fn clone(&self) -> Self {
                #[cfg(segment_counts)]
                crate::probe(stringify!($name), "clone", self.as_slice().len());
                Self {
                    data: self.data.clone(),
                    #[cfg(segment_counts)]
                    unread_copy: std::cell::Cell::new(true),
                }
            }
        }

        #[cfg(segment_counts)]
        impl Drop for $name {
            fn drop(&mut self) {
                if self.unread_copy.get() {
                    crate::probe(stringify!($name), "unread", self.data.len());
                }
            }
        }

        impl Deref for $name {
            type Target = [$item];
            fn deref(&self) -> &Self::Target {
                self.as_slice()
            }
        }

        impl<'a> IntoIterator for &'a $name {
            type Item = &'a $item;
            type IntoIter = std::slice::Iter<'a, $item>;
            fn into_iter(self) -> Self::IntoIter {
                self.iter()
            }
        }

        impl PartialEq for $name {
            fn eq(&self, other: &Self) -> bool {
                self.as_slice() == other.as_slice()
            }
        }
        impl Eq for $name {}

        impl std::hash::Hash for $name {
            fn hash<H: std::hash::Hasher>(&self, h: &mut H) {
                self.as_slice().hash(h);
            }
        }

        impl std::fmt::Debug for $name {
            fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
                self.as_slice().fmt(f)
            }
        }
    };
}

#[cfg(not(share_atoms))]
segment!(Atoms, Simple, Vec<Simple>);
#[cfg(all(share_atoms, not(thin)))]
segment!(Atoms, Simple, std::rc::Rc<[Simple]>);
#[cfg(all(share_atoms, thin))]
segment!(Atoms, Simple, std::rc::Rc<Vec<Simple>>);

#[cfg(not(share_parts))]
segment!(Parts, ComplexComponent, Vec<ComplexComponent>);
#[cfg(all(share_parts, not(thin)))]
segment!(Parts, ComplexComponent, std::rc::Rc<[ComplexComponent]>);
#[cfg(all(share_parts, thin))]
segment!(Parts, ComplexComponent, std::rc::Rc<Vec<ComplexComponent>>);
