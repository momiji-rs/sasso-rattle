"""Cross selector shapes, line breaks, targeting and registration order."""
import hashlib
from itertools import product
import json
import re
import subprocess as sp
from tempfile import TemporaryDirectory
from pathlib import Path

from segments_bench import BIN, BUILD, ROOT, compare, run, save


def matrix():
    shapes = ("T", ".outer T:hover", ".a > T + .end", "T.b,\n.side T", ".host:is(T, .b)", "T[dir=ltr] ~ .y")
    blocks = []
    for shape, kind, order, nested in product(shapes, (".", "%", "#"), ("first", "last"), (False, True)):
        i = len(blocks)
        key = f"{kind}target-{i}"
        rule = shape.replace("T", key) + f" {{ z-index: {i}; }}"
        prefix = f".scope-{i} " if nested else ""
        extension = f"{prefix}.e-{i} {{ @extend {key}; }}\n.a-{i} {{ @extend .e-{i}; }}"
        blocks.append("\n".join((rule, extension) if order == "first" else (extension, rule)))
    return "\n".join(blocks), len(blocks)


def capture(folder):
    source, n = matrix()
    path = folder / "matrix.scss"
    path.write_text(source)
    files = [path, ROOT / "segments/guards.scss", ROOT / "segments/weave.scss", ROOT / "segments/parse.scss"]
    failure = ROOT / "lists/late-error.scss"
    dart = json.loads(sp.check_output(["node", ROOT / "lists/oracle.cjs", failure, *files]))
    styles = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", *files]))

    def mapped(file):
        outputs = []
        for mode in BIN:
            p = sp.run([BUILD / f"segments-{mode}-maps", file], check=True, capture_output=True)
            outputs.append((p.stdout, p.stderr))
        assert all(pair == outputs[0] for pair in outputs)
        return outputs[0][0].decode().splitlines()

    for line, expected in zip(mapped(failure), dart["errors"], strict=True):
        m = re.match(r'^Err\(Error \{ message: (".*?"), line: (\d+), col: (\d+),', line)
        assert m and [json.loads(m[1]), int(m[2]), int(m[3])] == expected
    result = {}
    for file, css, maps in zip(files, styles, dart["mappings"], strict=True):
        lines = mapped(file)
        assert len(lines) == 4
        row = {}
        for i, style in enumerate(("expanded", "compressed")):
            actual = json.loads(lines[2*i])["mappings"]
            assert actual == maps[i], (file.name, style, actual[:100], maps[i][:100])
            assert json.loads(lines[2*i+1]) == css[i]
            for label, binary in BIN.items():
                out, _ = run(binary, file, "stream" if i == 0 else "stream-c")
                compare(file, label, css[i].encode(), out)
            row[style] = {kind: hashlib.sha256(s.encode()).hexdigest()
                          for kind, s in (("css", css[i]), ("mappings", actual))}
        result[file.name] = row
        print(file.name, "matched CSS and VLQ mappings", flush=True)
    save("maps", dict(version=dart["version"], combinations=n, errors=dart["errors"], sha256=result))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    with TemporaryDirectory(dir=BUILD) as tmp:
        capture(Path(tmp))
