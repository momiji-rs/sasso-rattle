"""Compare both callable plans and each individual mode against experiment 28."""
from argparse import ArgumentParser
from storage_spec import BUILD, check_all

MODES = ("off", "function", "mixin", "all")

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    timed = parser.parse_args().timed
    suffix = "timed" if timed else "spec"
    check_all({"base": (BUILD / f"lists-after_cache-{suffix}", "all"),
               **{m: (BUILD / f"plans-{suffix}", m) for m in MODES}},
              "plans-timed" if timed else "plans")
