"""Compare every SCSS result and error with the experiment 47 names build."""
from argparse import ArgumentParser
from reads_bench import MODES
from storage_spec import BUILD, check_all

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--timed", action="store_true")
    suffix = "timed" if parser.parse_args().timed else "spec"
    check_all({"base": (BUILD / f"coverage-names-{suffix}", "stream"),
               **{m: (BUILD / f"reads-{m}-{suffix}", "stream") for m in MODES}},
              "reads" if suffix == "spec" else "reads-timed")
