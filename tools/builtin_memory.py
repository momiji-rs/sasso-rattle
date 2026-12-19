"""Sample process peak RSS after one compile on Linux, outside the timers."""
import json
from pathlib import Path
from select import select
from statistics import median
import subprocess as sp

from builtin_bench import BUILD, ENGINES, PROJECTS, STOCK, compare, inputs, run


def peak(binary, path, expected):
    # Each framework emits more than one 4 KiB pipe. The driver writes
    # stdout only after compile() has returned, then blocks until drained.
    # This keeps /proc available even for the shortest compilation.
    if len(expected) <= 4096:
        raise ValueError("CSS would fit in the pipe")
    with sp.Popen([binary, "compile", path, "0"], stderr=sp.DEVNULL,
                  stdout=sp.PIPE, pipesize=4096) as proc:
        try:
            if not select([proc.stdout], [], [], 30)[0] or proc.poll() is not None:
                raise RuntimeError("Driver failed to reach the output barrier")
            status = Path(f"/proc/{proc.pid}/status").read_text()
            line = next(s for s in status.splitlines() if s.startswith("VmHWM:"))
        finally:
            data, _ = proc.communicate()
    if proc.returncode or line.split()[2] != "kB":
        raise RuntimeError("Unexpected peak RSS record")
    compare(path, binary.name, expected, data.split(b"\n", 1)[1])
    return int(line.split()[1])


if __name__ == "__main__":
    paths = inputs()
    measurements = {}
    for name in PROJECTS:
        path = paths[name]
        css, _ = run(STOCK, path, "compile")
        engines = {"stock": STOCK, **ENGINES}
        rows = {k: [] for k in engines}
        for i in range(5):
            for k in reversed(engines) if i % 2 else engines:
                rows[k].append(peak(engines[k], path, css))
        measurements[name] = rows
        print(name, {k: median(v) for k, v in rows.items()}, "KiB")
    (BUILD / "builtin-rss-kib.json").write_text(json.dumps(measurements, indent=2) + "\n")
