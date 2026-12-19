"""Compare two multi-selector guards with experiment 26's single-read compiler."""
import hashlib
import json
import os
import re
import subprocess as sp

from audit_inputs import unpack
from dimensions_bench import (BUILD, ROOT, STOCK, ENGINES as PREVIOUS, arguments, compare, inputs as previous,
                              measure, run, timed, verify)
from lists_spec import VARIANTS

OLD = PREVIOUS["single"]
MODES = ("baseline", *VARIANTS)
FIELDS = ("checked", "entries", "kept", "parsed", "independent", "extended", "cached")
GENERATED = ("list_unique", "list_repeat", "list_first", "list_last", "list_unsupported", "list_long")
CACHED = ("cached_first", "cached_last", "cached_unsupported")
GUARDS = ("list_guards", "list_syntax")
CASES = ("bootstrap", "bulma", "fontawesome", "large", "extend_heavy", *GENERATED)


def inputs():
    paths = previous()
    assert not set(paths).intersection((*GENERATED, *CACHED, *GUARDS))
    paths["list_guards"] = ROOT / "lists/guards.scss"
    paths["list_syntax"] = ROOT / "lists/syntax.scss"
    for name in (*GENERATED, *CACHED):
        width = 32 if name == "list_long" else 8
        labels = [f".item-{i}" for i in range(width)]
        if name != "list_repeat" and name not in CACHED:
            labels[1] += "-#{$i}"
        if name in ("list_first", "cached_first"):
            labels[0] = ".target"
        if name in ("list_last", "cached_last"):
            labels[-1] = ".target"
        if name in ("list_unsupported", "cached_unsupported"):
            labels[-1] = ".item > .nested"
        path = BUILD / f"{name}.scss"
        path.write_text(".target { width: 0; }\n@for $i from 1 through 512 {\n  " +
                        ",\n  ".join(labels) + " { width: $i * 1px; }\n}\n.extra { @extend .target; }\n")
        paths[name] = path
    return paths


def oracle(paths):
    failure = ROOT / "lists/late-error.scss"
    names = (*GUARDS, *GENERATED, *CACHED)
    data = json.loads(sp.check_output(["node", ROOT / "lists/oracle.cjs", failure, *(paths[k] for k in names)]))

    def fail(binary):
        p = sp.run([BUILD / binary, "all"], input=(str(failure) + "\n").encode(), capture_output=True, check=True)
        return p.stdout, p.stderr

    ref = fail("dimensions-single-spec")
    assert all(fail(f"lists-{v}-spec") == ref for v in VARIANTS)
    for line, error in zip(ref[0].decode().splitlines(), data["errors"], strict=True):
        match = re.match(r'^Err\(Error \{ message: (".*?"), line: (\d+), col: (\d+),', line)
        assert match and [json.loads(match[1]), int(match[2]), int(match[3])] == error
    data["mappings"] = dict(zip(names, data["mappings"], strict=True))
    return data


def observe(path, version, suffix, css, mapped):
    env = os.environ.copy()
    env.pop("LISTS_MAP", None)
    if mapped:
        env["LISTS_MAP"] = "1"
    p = sp.run([BUILD / f"lists-{version}-observer", "all" + suffix, path, "0"],
               env=env, capture_output=True, check=True)
    header, output = p.stdout.split(b"\n", 1)
    assert int(header) == len(output)
    compare(path, version + " observer CSS", css, output)
    lines = p.stderr.splitlines(keepends=True)
    counts, = [json.loads(line[6:]) for line in lines if line.startswith(b"LISTS ")]
    stats = dict(zip(FIELDS, counts, strict=True))
    traffic, = [line for line in lines if line.startswith(b"TRAFFIC ")]
    log = b"".join(line for line in lines if not line.startswith((b"LISTS ", b"MAP ", b"TRAFFIC ")))
    if mapped:
        source_map, = [line[4:] for line in lines if line.startswith(b"MAP ")]
        return stats, log, source_map
    record = unpack(traffic)
    return stats, log, dict(total=record["total"], extend=record["by_phase"]["extend"],
                            emit=record["by_phase"]["emit"])


def check(paths):
    verify(paths, {})
    dart = oracle(paths)
    rows = {}
    for name, path in paths.items():
        for i, style in enumerate(("expanded", "compressed")):
            suffix = ("", "-c")[i]
            css, log = run(OLD, path, "all" + suffix)
            stock, stderr = run(STOCK, path, "compile" + suffix)
            compare(path, "stock", stock, css)
            compare(path, "stock stderr", stderr, log)
            for v in VARIANTS:
                out, diagnostics = run(BUILD / f"lists-{v}-run", path, "all" + suffix)
                compare(path, v, css, out)
                compare(path, v + " stderr", log, diagnostics)
            if name not in (*CASES, *CACHED, *GUARDS, "extend_guards", "selector_lists"):
                continue
            row = {}
            for v in MODES:
                counts, plain_log, traffic = observe(path, v, suffix, css, False)
                compare(path, v + " observer log", log, plain_log)
                map_counts, map_log, source_map = observe(path, v, suffix, css, True)
                if v == "baseline":
                    expected = source_map, map_log
                assert (source_map, map_log) == expected, (name, style, v)
                assert map_counts == counts, (name, style, v, map_counts, counts)
                row[v] = dict(counts=counts, **traffic)
            if name in dart["mappings"]:
                mapping = json.loads(source_map)["mappings"]
                assert mapping == dart["mappings"][name][i], (name, style)
                row["mapping_sha256"] = hashlib.sha256(mapping.encode()).hexdigest()
            rows.setdefault(name, {})[style] = row
            if not suffix:
                print(name, row["before_cache"]["counts"], flush=True)
    result = dict(inputs=len(paths), version=dart["version"], errors=dart["errors"], cases=rows)
    (BUILD / "lists-counts.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"Verified {len(paths)} CSS inputs, {len(rows)} mapped inputs and one error in both styles.")


def cases(selected):
    for name in selected:
        for v in VARIANTS:
            yield v, name, (OLD, "all"), (BUILD / f"lists-{v}-run", "all")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        confirm = os.getenv("LISTS_CONFIRM") == "1"
        cached = os.getenv("LISTS_CACHED") == "1"
        workloads = list(cases(CACHED if cached else CASES))
        if confirm:
            workloads.reverse()
        label = "lists-cached" if cached else "lists"
        measure(args, paths, workloads, label + ("-confirm" if confirm else "") + ".json", timed)
    else:
        check(paths)
