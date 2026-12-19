"""Reprofile the combined evaluator against experiment 37 and stock."""
import json
import sys

from hotspots import BUILD, arguments, check, measure, observers
from tailguard_bench import BIN as BEFORE
from prune_bench import BIN, inputs
from profile32_owners import instrument, observe

VERSIONS = {"before": (BEFORE, "stream"), "after": (BIN["stream"], "stream")}
SOURCES = {"before": "tailguard", "after": "prune"}
STACK = observers("stack", VERSIONS, SOURCES)
METER = observers("meter", VERSIONS, SOURCES)
METER["after"] = (BUILD / "prune-stream-meter", "stream")


def save(name, data):
    (BUILD / f"profile46-{name}.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions are required")
    if sys.argv[1:] == ["--instrument"]:
        instrument("prune")
        sys.exit()
    args = arguments()
    paths = inputs()
    if args.bench:
        measure(args, paths, VERSIONS, STACK, save, contexts=True)
    else:
        check(paths, VERSIONS, STACK, METER, save)
        from audit_inputs import CASES
        owners = {}
        for name in CASES:
            styles = [{v: observe(v, paths[name], suffix, VERSIONS, SOURCES) for v in VERSIONS}
                      for suffix in ("", "-c")]
            assert styles[0] == styles[1], name
            owners[name] = styles[0]
        save("owners", owners)
