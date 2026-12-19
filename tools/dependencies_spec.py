"""Compare dependency tracking and backoff against experiment 30."""
from argparse import ArgumentParser
from storage_spec import BUILD, check_all

MODES = ("base", "watch", "backoff", "both")

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    timed = parser.parse_args().timed
    suffix = "timed" if timed else "spec"
    check_all({"base": (BUILD / f"pathmemo-{suffix}", "bounded"),
               **{("control" if m == "base" else m): (BUILD / f"dependencies-{suffix}", m)
                  for m in MODES}},
              "dependencies-timed" if timed else "dependencies")
