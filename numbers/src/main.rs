// Replay finite, simple-unit inputs captured at Number::write_css.
mod kernels;

use std::hint::black_box;
use std::time::Instant;

fn main() {
    let mut args = std::env::args().skip(1);
    let mode = args.next().unwrap();
    let input = std::fs::read_to_string(args.next().unwrap()).unwrap();
    let count = args.next().unwrap().parse::<usize>().unwrap();
    let compressed = mode == "c";
    let raw = mode == "r";
    assert!(raw || compressed || mode == "e");
    let mut rows = Vec::new();
    let mut rest = input.as_str();
    while !rest.is_empty() {
        let (header, payload) = rest.split_once('\n').unwrap();
        let (bits, size) = header.split_once(' ').unwrap();
        let value = f64::from_bits(bits.parse::<u64>().unwrap());
        let (unit, tail) = payload.split_at(size.parse::<usize>().unwrap());
        assert!(value.is_finite() && (!raw || value.fract() != 0.0));
        rows.push((value, unit));
        rest = tail;
    }
    let mut out = String::with_capacity(input.len() * 2);
    let mut start = Instant::now();
    for step in 0..=count {
        if step == 1 {
            start = Instant::now();
        }
        out.clear();
        for &(value, unit) in &rows {
            if raw {
                kernels::ryu::format64(value, &mut out);
            } else {
                kernels::push_num(&mut out, value, compressed);
                kernels::push_unit_escaped(&mut out, unit);
            }
            if count == 0 {
                print!("{}\n{}", out.len(), out);
                out.clear();
            }
        }
        black_box(&out);
    }
    if count != 0 {
        eprintln!("{}", start.elapsed().as_nanos());
        print!("{}", out);
    }
}
