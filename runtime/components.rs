// Opt-in component generator experiment, NOT a general Sass optimization.
// The caller supplies a trusted, independent component recipe. Row names
// must be pure interpolation holes and the first class must contain the name.
// The program must have no other output or observable side effects.
use sasso_core::{compile, Options, OutputStyle, ScopedAlloc};
use std::collections::HashMap;
use std::fmt::Write;
use std::hint::black_box;
use std::time::Instant;

#[global_allocator]
static ALLOC: ScopedAlloc = ScopedAlloc;

const MARKER: &str = "SassoComponentHole";

#[derive(Default)]
struct Cache {
    recipe: Option<(String, String, OutputStyle)>,
    parts: HashMap<String, Vec<String>>,
}

fn row(line: &str) -> Option<(&str, &str)> {
    let (name, color) = line
        .trim()
        .strip_prefix("(\"")?
        .strip_suffix("),")?
        .split_once("\", ")?;
    if !name.starts_with(|c: char| c.is_ascii_alphabetic())
        || !name.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'-')
        || color.len() != 7
        || !color.starts_with('#')
        || !color[1..].bytes().all(|b| b.is_ascii_hexdigit())
    {
        return None;
    }
    Some((name, color))
}

impl Cache {
    fn render(&mut self, text: &str, options: &Options<'_>, style: OutputStyle) -> Option<String> {
        if !text.is_ascii() || text.contains(MARKER) {
            return None;
        }
        let (head, rest) = text.split_once(": (\n")?;
        let (items, tail) = rest.split_once("\n);")?;
        if !self
            .recipe
            .as_ref()
            .is_some_and(|(h, t, s)| h == head && t == tail && *s == style)
        {
            self.parts.clear();
            self.recipe = Some((head.into(), tail.into(), style));
        }
        let rows: Vec<_> = items.lines().map(row).collect::<Option<_>>()?;
        let mut missing = Vec::new();
        let mut seen = std::collections::HashSet::new();
        for &(_, color) in &rows {
            if !self.parts.contains_key(color) && seen.insert(color) {
                missing.push(color);
            }
        }
        // The original compiler handles high-cardinality batches.
        if missing.len() * 2 > rows.len() {
            return None;
        }
        let sep = if style == OutputStyle::Expanded {
            "\n\n"
        } else {
            ""
        };
        if !missing.is_empty() {
            let mut reduced = format!("{head}: (\n");
            let mut markers = Vec::new();
            for (i, color) in missing.iter().enumerate() {
                let marker = format!("{MARKER}{i}X");
                writeln!(reduced, "  (\"{marker}\", {color}),").ok()?;
                markers.push(marker);
            }
            write!(reduced, ");{tail}").ok()?;
            let css = compile(&reduced, options).ok()?;
            let prefix = css.split_once(&markers[0])?.0;
            if !prefix.starts_with('.')
                || !prefix[1..]
                    .bytes()
                    .all(|b| b.is_ascii_alphanumeric() || b == b'-')
            {
                return None;
            }
            let mut rest = css.as_str();
            let mut templates = Vec::new();
            for (i, marker) in markers.iter().enumerate() {
                let fragment = if let Some(next) = markers.get(i + 1) {
                    let boundary = rest.find(&format!("{sep}{prefix}{next}"))?;
                    let fragment = &rest[..boundary];
                    rest = &rest[boundary + sep.len()..];
                    fragment
                } else {
                    rest
                };
                let pieces: Vec<_> = fragment.split(marker).map(String::from).collect();
                if pieces.len() < 2 || pieces.iter().any(|s| s.contains(MARKER)) {
                    return None;
                }
                templates.push(pieces);
            }
            self.parts
                .extend(missing.into_iter().map(str::to_owned).zip(templates));
        }
        let mut size = 0;
        let mut plan = Vec::with_capacity(rows.len());
        for (name, color) in rows {
            let pieces = self.parts.get(color)?;
            size += pieces.iter().map(String::len).sum::<usize>()
                + name.len() * (pieces.len() - 1)
                + sep.len();
            plan.push((name, pieces));
        }
        let mut out = String::with_capacity(size);
        for (i, (name, pieces)) in plan.into_iter().enumerate() {
            if i != 0 {
                out.push_str(sep);
            }
            out.push_str(&pieces[0]);
            for part in &pieces[1..] {
                out.push_str(name);
                out.push_str(part);
            }
        }
        Some(out)
    }
}

fn main() {
    let mut args = std::env::args().skip(1);
    let mode = args.next().unwrap();
    let text = std::fs::read_to_string(args.next().unwrap()).unwrap();
    let count = args.next().unwrap().parse::<usize>().unwrap();
    let style = if mode.ends_with("-c") {
        OutputStyle::Compressed
    } else {
        OutputStyle::Expanded
    };
    let mode = mode.strip_suffix("-c").unwrap_or(&mode);
    let options = Options::default().with_style(style);
    let edited = text.replacen("(\"", "(\"edited-", 1);
    let edit = mode == "edit" || mode == "stock-edit";
    let mut cache = Cache::default();
    let mut run = |input: &str| {
        let candidate = match mode {
            "stock" | "stock-edit" => None,
            "fresh" => Cache::default().render(input, &options, style),
            "edit" => cache.render(input, &options, style),
            _ => panic!("unknown benchmark mode"),
        };
        candidate.unwrap_or_else(|| compile(input, &options).unwrap())
    };
    let mut output = run(&text);
    if edit {
        let changed = run(&edited);
        assert_ne!(output, changed);
        output.push_str(&changed);
    }
    let start = Instant::now();
    for _ in 0..count {
        drop(black_box(run(black_box(&text))));
        if edit {
            drop(black_box(run(black_box(&edited))));
        }
    }
    if count > 0 {
        eprintln!("{}", start.elapsed().as_nanos());
    } else {
        println!("{}", output.len());
    }
    print!("{}", output);
}
