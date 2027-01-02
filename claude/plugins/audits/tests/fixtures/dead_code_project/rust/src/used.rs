use std::fmt;

pub struct Thing;

impl Thing {
    pub fn new() -> Thing { Thing }
    pub fn size(&self) -> usize { 1 }
}

impl fmt::Display for Thing {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result { write!(f, "thing") }
}

pub fn helper() {}

pub fn never_called() { helper(); }

fn private_dead() {}

fn used_by_inline_test() {}

#[no_mangle]
pub extern "C" fn exported_c() {}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn t() { used_by_inline_test(); helper(); }
}
