"""Compare selector list checks with experiment 26."""
from argparse import ArgumentParser
from storage_spec import BUILD, check_all

VARIANTS = ("before_cache", "after_cache")

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    timed = parser.parse_args().timed
    suffix = "timed" if timed else "spec"
    old = BUILD / ("dimensions-single-timed" if timed else "dimensions-single-spec")
    check_all({"base": (old, "all"),
               **{v: (BUILD / f"lists-{v}-{suffix}", "all") for v in VARIANTS}},
              "lists-timed" if timed else "lists")
