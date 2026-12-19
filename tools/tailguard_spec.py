"""Compare loop execution plans against experiment 36."""
from argparse import ArgumentParser
from storage_spec import BUILD, check_all

MODES = ("off", "before", "after", "both", "stream")

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    timed = parser.parse_args().timed
    suffix = "timed" if timed else "spec"
    check_all({"base": (BUILD / f"scan-{suffix}", "rows"),
               **{m: (BUILD / f"tailguard-{suffix}", m)
                  for m in MODES}},
              "tailguard-timed" if timed else "tailguard")
