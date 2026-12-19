"""Compare both memoization limits and disabled mode against experiment 29."""
from argparse import ArgumentParser
from storage_spec import BUILD, check_all

MODES = ("off", "one", "bounded")

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    timed = parser.parse_args().timed
    suffix = "timed" if timed else "spec"
    check_all({"base": (BUILD / f"plans-{suffix}", "all"),
               **{m: (BUILD / f"pathmemo-{suffix}", m) for m in MODES}},
              "pathmemo-timed" if timed else "pathmemo")
