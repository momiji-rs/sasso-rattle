"""Compare color reuse against experiment 30."""
from argparse import ArgumentParser
from storage_spec import BUILD, check_all

MODES = ("off", "hsl", "channels", "all")

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    timed = parser.parse_args().timed
    suffix = "timed" if timed else "spec"
    check_all({"base": (BUILD / f"pathmemo-{suffix}", "bounded"),
               **{m: (BUILD / f"shades-{suffix}", m)
                  for m in MODES}},
              "shades-timed" if timed else "shades")
