"""Exercise map mutation, cache invalidation and aliasing against the pinned oracle."""
import hashlib
import json
from pathlib import Path
from random import Random
import subprocess as sp
from tempfile import TemporaryDirectory

from writeidx_bench import BIN, BUILD, ROOT, STOCK, compare, run, save


def source(seed):
    rng = Random(seed)
    size = (62, 63, 64, 65, 67, 68, 128, 257)[seed % 8]
    lines = ['@use "sass:map" as m;', '@use "sass:meta";', '@mixin edit {',
             '$a: (true: flag, 1in: unit);', '$b: ();',
             f'@for $i from 1 through {size} {{',
             '$a: m.set($a, "k#{$i}", $i);', '$b: m.set($b, "k#{$i}", -$i);', '}',
             '$saved: $a;', '$key: added;', '@for $step from 1 through 6 {',
             '.check-#{$step} { seen: m.has-key($a, $key); old: m.get($a, $key); }',
             '$a: m.set($a, $key, $step);', '}']
    for i in range(48):
        target = rng.choice(("$a", "$a", "$b"))
        n = rng.randrange(1, size + 8)
        key = rng.choice((f'"k{n}"', f'k{n}', '96px', 'true', '"true"', '"λ"', '"added"'))
        op = rng.randrange(10)
        if op == 0:
            lines.append(f'$saved: {target};')
        elif op == 1:
            lines.append(f'{target}: m.remove({target}, {key});')
        elif op == 2:
            lines.append(f'{target}: m.set({target}, {key}, m.get($saved, {key}));')
        elif op == 3:
            lines.append(f'{target}: m.set({target}, tree, k{n}, {i});')
        else:
            lines.append(f'{target}: m.set({target}, {key}, {i});')
    lines += ['.result { a: meta.inspect($a); b: meta.inspect($b); saved: meta.inspect($saved); }',
              '}', '@include edit;']
    return "\n".join(lines) + "\n"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(folder):
    files = []
    for i in range(32):
        path = folder / f"sequence-{i}.scss"
        path.write_text(source(i))
        files.append(path)
    expected = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", *files]))
    results = []
    for path, styles in zip(files, expected, strict=True):
        row = {"source": digest(path.read_bytes())}
        for suffix, text in zip(("", "-c"), styles, strict=True):
            ref, stderr = run(STOCK, path, "compile" + suffix)
            compare(path, "Dart Sass", text.encode(), ref)
            for label, driver in BIN.items():
                css, log = run(driver, path, "stream" + suffix)
                compare(path, label, ref, css)
                compare(path, label + " stderr", stderr, log)
            row["compressed" if suffix else "expanded"] = digest(ref)
        results.append(row)
    save("sequences", results)
    print(len(files), "seeded inputs matched across both output styles")


if __name__ == "__main__":
    with TemporaryDirectory(dir=BUILD) as tmp:
        check(Path(tmp))
