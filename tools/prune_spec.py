"""Compare extension variants with experiment 44 on all SCSS cases."""
from argparse import ArgumentParser
from storage_spec import BUILD, check_all

MODES = ("miss", "bare", "stream")

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    suffix = "timed" if parser.parse_args().timed else "spec"
    check_all({"base": (BUILD / f"leaf-join-{suffix}", "stream"),
               **{m: (BUILD / f"prune-{m}-{suffix}", "stream") for m in MODES}},
              "prune" if suffix == "spec" else "prune-timed")
