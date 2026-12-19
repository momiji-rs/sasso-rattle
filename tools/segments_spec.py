"""Compare each selector layout with experiment 37 on all SCSS cases."""
from argparse import ArgumentParser
from storage_spec import BUILD, check_all

MODES = ("atoms", "parts", "both", "thin")

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    suffix = "timed" if parser.parse_args().timed else "spec"
    check_all({"base": (BUILD / f"tailguard-{suffix}", "stream"),
               **{m: (BUILD / f"segments-{m}-{suffix}", "stream") for m in MODES}},
              "segments" if suffix == "spec" else "segments-timed")
