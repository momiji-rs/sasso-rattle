"""Compare interpolation variants with experiment 41 on all SCSS cases."""
from argparse import ArgumentParser
from storage_spec import BUILD, check_all

MODES = ("single", "buffer", "append")

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    suffix = "timed" if parser.parse_args().timed else "spec"
    check_all({"base": (BUILD / f"arguments-pos-{suffix}", "stream"),
               **{m: (BUILD / f"splice-{m}-{suffix}", "stream") for m in MODES}},
              "splice" if suffix == "spec" else "splice-timed")
