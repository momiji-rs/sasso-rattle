// Compiled unchanged by rustc and Rattle. Only Rattle links the proved scanner.
mod kernels;

use std::hint::black_box;
use std::time::Instant;

fn tag(answer: Option<bool>) -> char {
    match answer {
        None => 'N',
        Some(false) => 'F',
        Some(true) => 'T',
    }
}

// Check mode preserves item boundaries. Timed runs use the original append API.
fn boundary(out: &mut String, check: bool) {
    if check {
        print!("{}\n{}", out.len(), out);
        out.clear();
    }
}

fn main() {
    let mut args = std::env::args().skip(1);
    let mode = args.next().unwrap();
    let input = std::fs::read_to_string(args.next().unwrap()).unwrap();
    let count = args.next().unwrap().parse::<usize>().unwrap();
    let check = count == 0;

    let mut words = Vec::new();
    let mut deltas = Vec::new();
    let mut numbers = Vec::new();
    match mode.as_str() {
        "s" | "p" | "u" => {
            let mut rest = input.as_str();
            while !rest.is_empty() {
                let (length, payload) = rest.split_once('\n').unwrap();
                let (word, tail) = payload.split_at(length.parse::<usize>().unwrap());
                words.push(word);
                rest = tail;
            }
        }
        "v" => {
            for line in input.lines() {
                deltas.push(line.parse::<i64>().unwrap());
            }
        }
        "r" => {
            for line in input.lines() {
                numbers.push(f64::from_bits(line.parse::<u64>().unwrap()));
            }
        }
        _ => panic!("unknown kernel"),
    }

    let mut out = String::with_capacity(input.len() * 3);
    let mut start = Instant::now();
    for n in 0..=count {
        if n == 1 {
            start = Instant::now();
        }
        out.clear();
        match mode.as_str() {
            "s" => {
                for &s in &words {
                    out.push(tag(kernels::canonical_plain(s)));
                    boundary(&mut out, check);
                }
            }
            #[cfg(feature = "proved_selector")]
            "p" => {
                for &s in &words {
                    out.push(tag(selector::classify(s.as_bytes())));
                    boundary(&mut out, check);
                }
            }
            "u" => {
                for &s in &words {
                    kernels::push_unquoted(&mut out, s, false);
                    boundary(&mut out, check);
                }
            }
            "v" => {
                for &delta in &deltas {
                    kernels::vlq_encode(delta, &mut out);
                    boundary(&mut out, check);
                }
            }
            "r" => {
                for &number in &numbers {
                    kernels::ryu::format64(number, &mut out);
                    boundary(&mut out, check);
                }
            }
            _ => panic!("unsupported mode"),
        }
        black_box(&out);
    }
    if !check {
        eprintln!("{}", start.elapsed().as_nanos());
        print!("{}", out);
    }
}
