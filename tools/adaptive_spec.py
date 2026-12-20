"""Compare every SCSS result and error with the experiment 56 Pairs build."""
from argparse import ArgumentParser
from adaptive_bench import MODES
from storage_spec import BUILD, check_all

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    suffix = "timed" if parser.parse_args().timed else "spec"
    check_all({"base": (BUILD / f"chroma-pairs-{suffix}", "stream"),
               **{m: (BUILD / f"adaptive-{m}-{suffix}", "stream") for m in MODES}},
              "adaptive" if suffix == "spec" else "adaptive-timed")
