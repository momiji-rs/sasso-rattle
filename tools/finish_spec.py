"""Compare both selector changes with experiment 39 on all SCSS cases."""
from argparse import ArgumentParser
from storage_spec import BUILD, check_all

MODES = ("reuse", "direct")

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    suffix = "timed" if parser.parse_args().timed else "spec"
    check_all({"base": (BUILD / f"segments-thin-{suffix}", "stream"),
               **{m: (BUILD / f"finish-{m}-{suffix}", "stream") for m in MODES}},
              "finish" if suffix == "spec" else "finish-timed")
