"""Compare rule variants with experiment 43 on all SCSS cases."""
from argparse import ArgumentParser
from storage_spec import BUILD, check_all

MODES = ("class", "block", "join")

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    suffix = "timed" if parser.parse_args().timed else "spec"
    check_all({"base": (BUILD / f"utility-stable-{suffix}", "stream"),
               **{m: (BUILD / f"leaf-{m}-{suffix}", "stream") for m in MODES}},
              "leaf" if suffix == "spec" else "leaf-timed")
