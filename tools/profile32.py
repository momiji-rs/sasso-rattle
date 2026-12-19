"""Compare experiments 26 and 30 with the phase boundaries from experiment 27."""
import json

from hotspots import BUILD, arguments, check, measure, observers
from pathmemo_bench import BIN, inputs
from dimensions_bench import ENGINES

VERSIONS = {"before": (ENGINES["single"], "all"), "after": (BIN, "bounded")}
SOURCES = {"before": "dimensions", "after": "pathmemo"}
STACK = observers("stack", VERSIONS, SOURCES)
METER = observers("meter", VERSIONS, SOURCES)


def save(name, data):
    (BUILD / f"profile32-{name}.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    args = arguments()
    paths = inputs()
    if args.bench:
        measure(args, paths, VERSIONS, STACK, save, contexts=True)
    else:
        check(paths, VERSIONS, STACK, METER, save)
