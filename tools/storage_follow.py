"""Check follow-up mitigations against each parent and the original build."""
import os

from storage_bench import ALL_ENGINES, BASE, ENGINES, arguments, inputs, measure, timed, verify
from output_process import measure_processes

NAMES = ("bootstrap", "bulma", "fontawesome", "large", "collections", "changing", "units")


def comparisons(confirm):
    for name in reversed(NAMES) if confirm else NAMES:
        if name in ("collections", "changing", "bulma", "bootstrap"):
            yield "once", name, (ENGINES["freeze"], "direct"), (ALL_ENGINES["once"], "direct")
        if name not in ("collections", "changing"):
            yield "pool", name, (ENGINES["combined"], "direct"), (ALL_ENGINES["pool"], "direct")
        if name in ("bootstrap", "bulma", "units"):
            yield "total", name, (BASE, "direct"), (ALL_ENGINES["pool"], "direct")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        verify(paths, ALL_ENGINES)
        confirm = os.getenv("STORAGE_CONFIRM") == "1"
        filename = "storage-follow-confirm.json" if confirm else "storage-follow.json"
        measure(args, paths, comparisons(confirm), filename, timed)
    else:
        engines = {v: (ALL_ENGINES[v], "direct") for v in ("base", "freeze", "once", "combined", "pool")}
        measure_processes(args, paths, engines, NAMES, "storage-follow")
