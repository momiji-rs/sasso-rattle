impl Evaluator<'_> {
    // A string in a single interpolation contributes its raw bytes even
    // when quoted. The enclosing expression decides whether to quote them.
    pub(super) fn shared_interpolation(&mut self, value: &Value) -> Result<Rc<str>, Error> {
        if let Value::Str(s) = value {
            #[cfg(splice_counts)]
            crate::probe("single", "shared", s.text.len());
            return Ok(s.text.clone());
        }
        #[cfg(splice_counts)]
        crate::probe("single", "formatted", 0);

        #[cfg(not(splice_buffer))]
        return Ok(interp_checked(value)?.into());

        #[cfg(splice_buffer)]
        {
            self.css_buf.clear();
            interp_checked_into(&mut self.css_buf, value)?;
            Ok(Rc::from(self.css_buf.as_str()))
        }
    }

    fn shared_parts(&mut self, pieces: &[TplPiece]) -> Result<Rc<str>, Error> {
        if let [TplPiece::Interp(inner)] = pieces {
            let v = self.eval_expr(inner)?;
            return self.shared_interpolation(&v);
        }

        #[cfg(not(splice_buffer))]
        return Ok(Rc::from(self.eval_template_parts(pieces)?));

        #[cfg(splice_buffer)]
        {
            // A nested evaluation can itself need a buffer. Detach ours
            // until all pieces have succeeded and the result owns its bytes.
            let mut out = std::mem::take(&mut self.css_buf);
            out.clear();
            out.reserve(template_capacity(pieces));
            self.fill_template(pieces, &mut out)?;
            #[cfg(splice_counts)]
            crate::probe("multi", "bytes", out.len());
            let text = Rc::from(out.as_str());
            if out.capacity() > self.css_buf.capacity() {
                self.css_buf = out;
            }
            Ok(text)
        }
    }
}
