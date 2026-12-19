"""Compare loop execution plans against experiment 35."""
from argparse import ArgumentParser
from storage_spec import BUILD, check_all

MODES = ("off", "eager", "lazy", "rows")

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    timed = parser.parse_args().timed
    suffix = "timed" if timed else "spec"
    check_all({"base": (BUILD / f"contrast-{suffix}", "all"),
               **{m: (BUILD / f"scan-{suffix}", m)
                  for m in MODES}},
              "scan-timed" if timed else "scan")
