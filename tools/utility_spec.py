"""Compare loop variants with experiment 42 on all SCSS cases."""
from argparse import ArgumentParser
from storage_spec import BUILD, check_all

MODES = ("prefix", "split", "stable")

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    suffix = "timed" if parser.parse_args().timed else "spec"
    check_all({"base": (BUILD / f"splice-append-{suffix}", "stream"),
               **{m: (BUILD / f"utility-{m}-{suffix}", "stream") for m in MODES}},
              "utility" if suffix == "spec" else "utility-timed")
