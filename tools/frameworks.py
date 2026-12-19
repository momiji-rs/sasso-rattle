"""External validation using pinned npm Sass entrypoints and local file imports."""
import hashlib
import json
import subprocess as sp

from runtime import BUILD, ROOT, arguments, compare, measure, output

MODULES = BUILD / "frameworks/node_modules"
PROJECTS = {
    "bootstrap": ("bootstrap", "5.3.8", "scss/bootstrap.scss"),
    "bulma": ("bulma", "1.0.4", "sass/_index.scss"),
    "fontawesome": ("@fortawesome/fontawesome-free", "6.7.2", "scss/fontawesome.scss"),
}
STOCK = BUILD / "framework-stock"


def timed(binary, mode, path, count):
    # Diagnostics are enabled for filesystem entries. The timer follows them.
    run = sp.run([binary, mode, path, str(count)], capture_output=True, check=True)
    return run.stdout, int(run.stderr.splitlines()[-1]) / count


def cases():
    for engine in ("index", "fold"):
        for name in PROJECTS:
            yield engine, name, (STOCK, "compile"), (BUILD / ("framework-" + engine), "compile")


def check():
    paths = {}
    for name, (package, version, entry) in PROJECTS.items():
        root = MODULES / package
        if json.loads((root / "package.json").read_text())["version"] != version:
            raise SystemExit(f"Expected {package}@{version}")
        paths[name] = root / entry
    dart = json.loads(sp.check_output(["node", ROOT / "runtime/oracle.cjs", *paths.values()]))
    checks = {}
    for (name, path), styles in zip(paths.items(), dart, strict=True):
        checks[name] = {"version": PROJECTS[name][1]}
        for mode, source in zip(("compile", "compile-c"), styles, strict=True):
            reference = output(STOCK, mode, path)
            for engine in ("index", "fold"):
                compare(path, engine, reference, output(BUILD / ("framework-" + engine), mode, path))
            oracle = source.encode()
            if oracle != reference:
                # The pinned compiler indents four Bootstrap banner lines.
                # Require the exact known difference and fail on any other byte.
                banner, sep, body = oracle.partition(b"*/")
                if (name, mode) != ("bootstrap", "compile-c") or not sep or banner.count(b"\n") != 4:
                    compare(path, "Dart Sass", oracle, reference)
                compare(path, "Bootstrap banner", banner.replace(b"\n", b"\n  ") + sep + body, reference)
                print("Bootstrap compressed CSS retains the stock eight-byte banner difference.")
            checks[name][mode] = {"sasso": hashlib.sha256(reference).hexdigest(),
                                  "dart_sass": hashlib.sha256(oracle).hexdigest()}
        print(f"Both candidates matched stock {name} in both styles.", flush=True)
    (BUILD / "framework-css.json").write_text(json.dumps(checks, indent=2) + "\n")
    return paths


if __name__ == "__main__":
    args = arguments()
    paths = check()
    if args.bench:
        measure(args, paths, cases(), "frameworks.json", timed)
