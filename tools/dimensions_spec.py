"""Compare same-unit operations with the direct dispatch driver."""
from argparse import ArgumentParser
from storage_spec import BUILD, check_all

VARIANTS = ("retry", "single", "wide")

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    timed = parser.parse_args().timed
    suffix = "timed" if timed else "spec"
    old = BUILD / ("dispatch-direct-timed" if timed else "dispatch-direct-spec")
    check_all({"base": (old, "all"),
               **{v: (BUILD / f"dimensions-{v}-{suffix}", "all") for v in VARIANTS}},
              "dimensions-timed" if timed else "dimensions")
