    // Call::lower caps every positional call at eight inputs. The slot
    // references outlive this scratch array, including the current map row.
    fn gather<'a>(&'a self, slots: &[&'a Value], buf: &mut [&'a Value; 8]) {
        for (out, input) in buf.iter_mut().zip(&self.inputs) {
            *out = match input {
                Input::Slot(i) => slots[*i],
                Input::Literal(v) => v,
            };
        }
    }

    fn render(&self, owner: &UserCallable, slots: &[&Value]) -> Option<Value> {
        let target = templates::lookup(owner, &self.name)?;
        let empty = Value::Null;
        let mut buf = [&empty; 8];
        self.gather(slots, &mut buf);
        templates::render(&target, &buf[..self.inputs.len()])
    }
