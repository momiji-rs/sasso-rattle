"""Compare parser classifications with the prior runtime matcher."""
from argparse import ArgumentParser
from storage_spec import BUILD, check_all

VARIANTS = ("filter", "direct")

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    timed = parser.parse_args().timed
    suffix = "timed" if timed else "spec"
    old = BUILD / ("fusion-timed-spec" if timed else "fusion-spec")
    check_all({"base": (old, "all"),
               **{v: (BUILD / f"dispatch-{v}-{suffix}", "all") for v in VARIANTS}},
              "dispatch-timed" if timed else "dispatch")
